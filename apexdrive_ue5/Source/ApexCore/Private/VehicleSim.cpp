#include "VehicleSim.h"

namespace apex
{
namespace
{
constexpr double kPeakSlip = 0.10;      // продольное проскальзывание на пике
constexpr double kPeakAngleF = 0.145;   // tan угла увода на пике (~8°)
constexpr double kPeakAngleR = 0.115;   // зад жёстче: лёгкая недостаточная поворачиваемость
constexpr double kLongGrip = 1.18;      // продольное сцепление выше бокового
constexpr double kWheelInertia = 1.3;
constexpr double kEngineInertia = 0.18;
constexpr double kMaxSubstep = 0.001;
}

double TireCurve(double rho)
{
	// Magic Formula с C=1.5; B = tan(60°) ставит пик ровно на rho=1.
	return std::sin(1.5 * std::atan(1.7320508075688772 * rho));
}

VehicleSim::VehicleSim(const CarSpec& spec, const Tuning& t)
	: car(ApplyTuning(spec, t)), brakeBias(Clamp(t.brakeBias, .4, .8)), camberGrip(Clamp(t.camberGrip, -.03, .03))
{
	if (car.gears.empty()) car.gears = {3.5, 2.1, 1.4, 1.0, 0.8};
	Reset();
}

void VehicleSim::Reset()
{
	wheels = {};
	gear = pendingGear = 1;
	stalled = false;
	engineOmega = car.idleRpm * 2 * kPi / 60;
	steerAngle = shiftTimer = shiftCooldown = 0;
}

Vec3 VehicleSim::WheelMount(int i) const
{
	const bool front = i < 2;
	const double x = front ? car.wheelbase * (1 - car.frontWeight) : -car.wheelbase * car.frontWeight;
	// Крепление подобрано так, что в покое ЦМ стоит на cgHeight.
	const double sag = kGravity / std::pow(2 * kPi * car.springHz, 2);
	return {x, (i % 2 ? 0.5 : -0.5) * car.track, -car.cgHeight + RayLength() - sag};
}

double VehicleSim::RestRideHeight() const { return car.cgHeight; }

double VehicleSim::MaxTorqueAt(double rpm) const
{
	if (rpm <= 0 || rpm >= car.redlineRpm * 1.02) return 0;
	const double omega = rpm * 2 * kPi / 60;
	const double ramp = Lerp(0.5, 1.0, SmoothStep(car.idleRpm * 0.6, car.torqueRpm > 0 ? car.torqueRpm : car.redlineRpm * 0.32, rpm));
	return std::min(car.torqueNm * ramp, car.powerW / omega);
}

double VehicleSim::GearRatio() const
{
	if (gear == 0) return 0;
	return (gear < 0 ? -car.gears[0] : car.gears[gear - 1]) * car.finalDrive;
}

void VehicleSim::UpdateGearbox(double dt, const DriverInput& in, double speed)
{
	shiftCooldown = std::max(0.0, shiftCooldown - dt);
	if (shiftTimer > 0)
	{
		shiftTimer -= dt;
		if (shiftTimer <= 0) gear = pendingGear;
		return;
	}
	int want = gear;
	const int top = static_cast<int>(car.gears.size());
	if (!assists.automatic)
	{
		if (in.shiftUp) want = std::min(top, gear + 1);
		if (in.shiftDown) want = std::max(-1, gear - 1);
	}
	else if (in.reverse)
	{
		if (speed < 2.0) want = -1;
	}
	else if (gear <= 0)
	{
		if (speed > -2.0) want = 1;
	}
	else
	{
		if (shiftCooldown <= 0)
		{
			auto rpmIn = [&](int g) { return std::abs(speed) / car.wheelRadius * car.gears[g - 1] * car.finalDrive * 60 / (2 * kPi); };
			auto pull = [&](int g) { return MaxTorqueAt(std::max(rpmIn(g), car.idleRpm)) * car.gears[g - 1]; };
			const double upAt = car.redlineRpm * Lerp(0.45, 0.97, Clamp(in.throttle * 1.2, 0, 1));
			// Обороты берём по скорости машины, чтобы пробуксовка не вызывала лишних переключений.
			if (gear < top && rpmIn(gear) > upAt && (rpmIn(gear) > car.redlineRpm * 0.99 || in.throttle < 0.7 || pull(gear + 1) > pull(gear) * 0.55)) want = gear + 1;
			else if (gear > 1 && rpmIn(gear) < car.redlineRpm * Lerp(0.22, 0.5, in.throttle) && rpmIn(gear - 1) < upAt * 0.85) want = gear - 1;
		}
	}
	if (want != gear)
	{
		pendingGear = want;
		shiftTimer = car.shiftTime;
		shiftCooldown = 0.5;
	}
}

SimOutput VehicleSim::Step(double dt, const DriverInput& raw, const BodyState& body, const std::array<WheelContact, 4>& contacts)
{
	SimOutput out;
	if (dt <= 0) return out;
	DriverInput in = raw;
	in.throttle = Clamp(in.throttle, 0, 1); in.brake = Clamp(in.brake, 0, 1); in.steer = Clamp(in.steer, -1, 1);
	in.clutch = Clamp(in.clutch, 0, 1); in.handbrake = Clamp(in.handbrake, 0, 1);

	const double speed = body.velocity.x;
	UpdateGearbox(dt, in, speed);

	const double steerTarget = in.steer * car.maxSteer;
	steerAngle += Clamp(steerTarget - steerAngle, -3.5 * dt, 3.5 * dt);

	auto apply = [&](const Vec3& f, const Vec3& at) { out.force += f; out.torque += Cross(at, f); };

	// Подвеска.
	const double w0 = 2 * kPi * car.springHz;
	struct Tire { double vx = 0, vy = 0, mu = 0, massShare = 0; Vec3 fwd, side, at; };
	std::array<Tire, 4> t;
	std::array<double, 4> quarter{};
	for (int i = 0; i < 4; ++i)
	{
		quarter[i] = car.mass * (i < 2 ? car.frontWeight : 1 - car.frontWeight) * 0.5;
		auto& w = wheels[i];
		w.grounded = contacts[i].hit && contacts[i].distance < RayLength();
		w.compression = w.grounded ? Clamp(RayLength() - contacts[i].distance, 0, kSuspTravel) : 0;
	}
	for (int i = 0; i < 4; ++i)
	{
		auto& w = wheels[i];
		if (!w.grounded) { w.load = 0; continue; }
		const Vec3 n = contacts[i].normal;
		const Vec3 mount = WheelMount(i);
		const Vec3 at{mount.x, mount.y, mount.z - contacts[i].distance};
		const Vec3 v = body.velocity + Cross(body.angularVelocity, at);
		const double k = quarter[i] * w0 * w0, c = 2 * car.damping * quarter[i] * w0;
		double f = k * w.compression - c * Dot(v, n) + (i < 2 ? car.antiRollFront : car.antiRollRear) * k * (w.compression - wheels[i ^ 1].compression);
		if (contacts[i].distance < car.wheelRadius) f += 6 * k * (car.wheelRadius - contacts[i].distance); // отбойник
		w.load = Clamp(f, 0, quarter[i] * kGravity * 6);
		apply(n * w.load, at);

		const double a = i < 2 ? steerAngle : 0.0;
		Vec3 fwd{std::cos(a), std::sin(a), 0};
		fwd = fwd - n * Dot(fwd, n);
		fwd = fwd * (1 / std::max(1e-6, Length(fwd)));
		t[i].fwd = fwd; t[i].side = Cross(n, fwd); t[i].at = at;
		t[i].vx = Dot(v, fwd); t[i].vy = Dot(v, t[i].side);
		const double loadRatio = w.load / (quarter[i] * kGravity);
		const double balance = 1 + (i < 2 ? camberGrip : -camberGrip);
		t[i].mu = car.grip * balance * contacts[i].surfaceGrip * Clamp(1.0 - 0.10 * (loadRatio - 1.0), 0.65, 1.12);
		t[i].massShare = w.load / kGravity;
	}

	// ESC: сравнивает рыскание с велосипедной моделью, подтормаживает одно колесо и сбрасывает газ.
	std::array<double, 4> escBrake{};
	double escThrottle = 1;
	absActive = escActive = false;
	if (assists.stability && in.handbrake < 0.1 && speed > 5)
	{
		const double yawMax = 0.95 * car.grip * kGravity * std::max(0.3, contacts[2].surfaceGrip) / speed;
		const double ideal = Clamp(speed * std::tan(steerAngle) / (car.wheelbase * (1 + speed * speed / 900)), -yawMax, yawMax);
		const double beta = std::atan2(body.velocity.y, speed);
		const double over = body.angularVelocity.z - ideal;
		const double excess = std::abs(over) - 0.10;
		const bool oversteer = over * body.angularVelocity.z > 0;
		if (excess > 0 && oversteer) escBrake[over > 0 ? 0 : 1] = std::min(1.0, excess * 4) * car.brakeTorque * 0.4;
		if (oversteer) escThrottle = Clamp(1 - excess * 3, 0.0, 1.0);
		escThrottle = std::min(escThrottle, Clamp(1 - (std::abs(beta) - 0.09) * 8, 0.0, 1.0));
		escActive = escBrake[0] + escBrake[1] > 0 || (escThrottle < 0.98 && in.throttle > 0.05);
	}

	const double ratio = GearRatio();
	const double share[4] = {car.frontDriveShare / 2, car.frontDriveShare / 2, (1 - car.frontDriveShare) / 2, (1 - car.frontDriveShare) / 2};
	const int steps = std::max(1, static_cast<int>(std::ceil(dt / kMaxSubstep)));
	const double h = dt / steps;
	std::array<double, 4> sumFx{}, sumFy{};
	const double idleOmega = car.idleRpm * 2 * kPi / 60;

	for (int s = 0; s < steps; ++s)
	{
		double drivenSlip = 0, gearboxOmega = 0;
		for (int i = 0; i < 4; ++i)
		{
			gearboxOmega += wheels[i].omega * share[i] * ratio;
			if (share[i] > 0) drivenSlip = std::max(drivenSlip, std::abs(wheels[i].slip));
		}
		// Двигатель и сцепление.
		double throttle = shiftTimer > 0 ? 0 : in.throttle * escThrottle;
		if (car.limiterKmh > 0) throttle *= Clamp((car.limiterKmh / 3.6 - speed) * 0.8, 0, 1);
		if (assists.tractionControl && in.handbrake < 0.1)
			throttle *= Clamp(1.0 - (drivenSlip - kPeakSlip * 0.95) / (kPeakSlip * 1.6), 0.0, 1.0);
		const double rpm = Rpm();
		double engineT = 0;
		if (!stalled)
		{
			engineT = MaxTorqueAt(rpm) * throttle * enginePower;
			engineT -= (12 + 0.045 * engineOmega) * (1 - throttle);
			if (engineOmega < idleOmega) engineT += (idleOmega - engineOmega) * 6;
		}
		else
		{
			engineT = -20 * std::min(1.0, engineOmega);
			if (in.clutch > 0.9 || assists.autoClutch) { stalled = false; engineOmega = idleOmega; }
		}
		double engage = 1 - in.clutch;
		if (ratio == 0 || shiftTimer > 0) engage = 0;
		else if (assists.autoClutch)
		{
			// Старт: сцепление держит обороты двигателя около зоны максимального момента.
			const double launch = Lerp(idleOmega * 1.05, (car.launchRpm > 0 ? car.launchRpm : car.redlineRpm * 0.45) * 2 * kPi / 60, in.throttle);
			if (std::abs(gearboxOmega) < launch) engage *= Clamp((engineOmega - idleOmega * 0.9) / std::max(1.0, launch - idleOmega * 0.9), 0, 1);
			if (in.throttle < 0.02 && std::abs(gearboxOmega) < idleOmega) engage = 0;
			if (in.handbrake > 0.5) engage *= 0.2;
		}
		double clutchT = 0;
		if (engage > 0)
		{
			const double wheelI = 4 * kWheelInertia / (ratio * ratio);
			const double reduced = kEngineInertia * wheelI / (kEngineInertia + wheelI);
			const double cap = car.torqueNm * 1.6 * engage;
			clutchT = Clamp((engineOmega - gearboxOmega) * reduced / h * 0.5, -cap, cap);
		}
		engineOmega = std::max(0.0, engineOmega + (engineT - clutchT) / kEngineInertia * h);
		if (!assists.autoClutch && engineOmega < idleOmega * 0.45) stalled = true;

		for (int i = 0; i < 4; ++i)
		{
			auto& w = wheels[i];
			const auto& c = contacts[i];
			const int other = i ^ 1;
			double drive = clutchT * ratio * share[i] * car.efficiency;
			if (share[i] > 0) // блокировка дифференциала
				drive += Clamp((wheels[other].omega - w.omega) * kWheelInertia / h * 0.2, -350, 350);

			double brake = in.brake * car.brakeTorque * (i < 2 ? brakeBias : 1 - brakeBias) * 0.5;
			if (assists.abs && std::abs(t[i].vx) > 2 && w.slip * (t[i].vx >= 0 ? 1 : -1) < -kPeakSlip * 1.15 && brake > 0) { brake *= 0.1; absActive = true; }
			if (i >= 2) brake = std::max(brake, in.handbrake * 3500);
			brake += escBrake[i];
			brake += c.rolling * w.load * car.wheelRadius;

			// Комбинированное скольжение; секущая жёсткость делает шаг безусловно устойчивым.
			const double ref = std::max(std::abs(t[i].vx), 1.0);
			const double limit = t[i].mu * w.load, peakAngle = i < 2 ? kPeakAngleF : kPeakAngleR;
			auto grip = [&](double omega, double& sx, double& sy)
			{
				sx = (omega * car.wheelRadius - t[i].vx) / ref / kPeakSlip;
				sy = -t[i].vy / ref / peakAngle;
				const double rho = std::max(1e-6, std::sqrt(sx * sx + sy * sy));
				return limit * TireCurve(rho) / rho;
			};
			double sx, sy;
			double g = grip(w.omega, sx, sy);
			const double kx = w.grounded ? g / (ref * kPeakSlip) * kLongGrip : 0;
			const double R = car.wheelRadius;
			const double denom = kWheelInertia + h * kx * R * R;
			double omega = (kWheelInertia * w.omega + h * (drive + kx * R * t[i].vx)) / denom;
			const double brakeStep = h * brake / denom;
			w.locked = std::abs(omega) <= brakeStep;
			omega = w.locked ? 0 : omega - std::copysign(brakeStep, omega);
			w.omega = omega;
			w.spinAngle = std::fmod(w.spinAngle + omega * h, 2 * kPi);
			if (w.grounded)
			{
				g = grip(omega, sx, sy);
				sumFx[i] += g * sx * kLongGrip; sumFy[i] += g * sy;
				w.slip = sx * kPeakSlip;
				w.slipAngle = std::atan(-sy * peakAngle);
			}
			else w.slip = w.slipAngle = 0;
		}
	}

	double align = 0;
	for (int i = 0; i < 4; ++i)
	{
		if (!wheels[i].grounded) continue;
		double fx = sumFx[i] / steps, fy = sumFy[i] / steps;
		// Сила за кадр не может развернуть скорость: убирает дрожание на стоянке и при низком FPS.
		const double capY = 0.6 * t[i].massShare * std::abs(t[i].vy) / dt;
		fy = Clamp(fy, -capY, capY);
		if (wheels[i].locked)
		{
			const double capX = 0.6 * t[i].massShare * std::abs(t[i].vx) / dt;
			fx = Clamp(fx, -capX, capX);
		}
		apply(t[i].fwd * fx + t[i].side * fy, t[i].at);
		if (i < 2)
		{
			const double sat = std::abs(std::tan(wheels[i].slipAngle)) / kPeakAngleF;
			const double trail = 0.035 * std::max(0.0, 1 - sat / 1.6) + 0.012; // пневматический + механический
			align -= fy * trail;
		}
	}
	out.wheelTorque = Clamp(align / (car.mass * kGravity * car.frontWeight * 0.032), -1, 1);

	// Аэродинамика.
	const double v = Length(body.velocity);
	const double q = 0.5 * 1.225 * v;
	apply(body.velocity * (-q * car.dragArea), {0, 0, 0});
	const double down = 0.5 * 1.225 * speed * speed * car.downforceArea;
	apply(body.up * (-down * 0.44), {WheelMount(0).x, 0, 0});
	apply(body.up * (-down * 0.56), {WheelMount(2).x, 0, 0});
	return out;
}
}
