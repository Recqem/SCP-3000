class_name EngineAudio
extends AudioStreamPlayer
## Sunet de motor sintetizat în timp real (AudioStreamGenerator) – fără fișiere audio.

const RATE := 22050.0

var car: Car
var _pb: AudioStreamGeneratorPlayback
var _phase := 0.0
var _phase2 := 0.0
var _lp := 0.0
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	var gen := AudioStreamGenerator.new()
	gen.mix_rate = RATE
	gen.buffer_length = 0.1
	stream = gen
	volume_db = -6.0
	play()
	_pb = get_stream_playback() as AudioStreamGeneratorPlayback


func _process(_delta: float) -> void:
	if _pb == null:
		return
	var frames := _pb.get_frames_available()
	if frames <= 0:
		return
	if car == null or not is_instance_valid(car):
		for i in frames:
			_pb.push_frame(Vector2.ZERO)
		return
	var freq := car.rpm / 60.0 * 2.0          # 4 cilindri: 2 aprinderi / rotație
	var load := 0.35 + 0.65 * car.in_throttle
	if car.nitro_active:
		load = 1.2
	var inc := freq / RATE
	var cutoff := 0.12 + 0.25 * load
	var vol := 0.32 * load
	for i in frames:
		_phase = fmod(_phase + inc, 1.0)
		_phase2 = fmod(_phase2 + inc * 0.5, 1.0)
		var saw := _phase * 2.0 - 1.0
		var pulse := 1.0 if _phase2 < 0.3 else -0.4
		var s := saw * 0.5 + pulse * 0.35 + (_rng.randf() * 2.0 - 1.0) * 0.07 * load
		_lp += (s - _lp) * cutoff
		_pb.push_frame(Vector2(_lp, _lp) * vol)
