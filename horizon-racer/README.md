# Horizon Racer — prototip de curse open-world pentru mobil (Godot 4)

Prototip jucabil de joc de curse arcade într-o lume deschisă, în stilul festivalurilor
open-world. E scris integral în GDScript și **nu folosește niciun asset extern**:
terenul, drumurile, copacii, casele, mașinile, interfața și chiar sunetul motorului
sunt generate din cod. Îl deschizi direct în Godot și apeși Play.

| Garaj | Cursă | Mod liber, noaptea |
|---|---|---|
| ![garaj](screenshots/garaj.png) | ![cursa](screenshots/cursa.png) | ![noapte](screenshots/noapte.png) |

*(Capturile sunt făcute cu renderer-ul software, deci pe un telefon arată mai bine.)*

## Cum îl deschizi

1. Instalează **Godot 4.3 sau mai nou** (testat pe 4.5.1). Varianta standard e suficientă, nu ai nevoie de .NET.
2. Project Manager → **Import** → alege `horizon-racer/project.godot`.
3. Apasă **F5 (Play)**. Prima pornire durează câteva secunde, cât se generează lumea.

Pe desktop poți juca atât cu tastatura, cât și cu mouse-ul pe controalele tactile
(mouse-ul emulează atingerile).

## Ce conține

| Cerință | Implementare |
|---|---|
| Cameră third-person | `chase_camera.gd`: urmărește mașina, FOV crescut cu viteza și nitro, 3 moduri (aproape, departe, capotă) plus orbită în meniu |
| Fizică VehicleBody3D | `car.gd`: accelerație cu curbă de cuplu, viteză maximă, frâne, marșarier, frână de mână pentru drift, drift din accelerație (RWD/AWD), nitro, rezistență aerodinamică și apăsare la sol, stabilizare în aer, asistență anti-spin |
| Hartă open-world | `world.gd`: 1 × 1 km de dealuri low-poly cu munți la margine, un lac, un circuit de ~1,8 km, două drumuri care traversează harta, un sat, peste 600 de copaci, stânci și 7 rampe |
| 3+ mașini | 4 mașini în `game_data.gd`: Vulpe Hatch (FWD), Falcon RS (RWD), Taur V8 (muscle car), Hyperion X (AWD), fiecare cu viteză, accelerație, control, masă și tracțiune diferite |
| Mod cursă | `race_manager.gd`: grilă de start, numărătoare inversă 3-2-1, 10 checkpoint-uri care trebuie trecute în ordine, 2 ture, cronometru, cel mai bun tur, poziție live față de 3 adversari AI, 3 niveluri de dificultate |
| AI | `ai_driver.gd`: urmărire de traseu (pure pursuit), viteză planificată după curbura drumului și distanța de frânare, nitro pe drepte, rubber banding, repunere automată pe drum |
| Mod liber + zi/noapte | `day_night.gd`: soarele și luna (DirectionalLight3D) se rotesc, cerul, ceața și lumina ambientală se schimbă, iar farurile se aprind noaptea (o zi întreagă durează 8 minute) |
| Bani / XP / deblocări | Recompense pe loc și dificultate, puncte de skill pentru drift și sărituri, niveluri, garaj cu cumpărare și selectare. Totul se salvează în `user://horizon_racer_save.cfg` |
| HUD | `hud.gd`, `gauge.gd`, `minimap.gd`: vitezometru cu treaptă, tahometru cu zonă roșie, bară de nitro, minimap rotit după mașină (cu adversarii și următorul checkpoint), timp, poziție, tur, bani și XP |
| Controale mobile | `touch_controls.gd`: multi-touch, joystick virtual flotant **sau** butoane ◀ ▶ **sau** înclinarea telefonului (accelerometru); butoane GAZ, FRÂNĂ, FRÂNĂ DE MÂNĂ și NITRO (cu indicator). Poți glisa degetul de pe GAZ pe FRÂNĂ fără să-l ridici |
| Landscape | `window/handheld/orientation = sensor_landscape`, stretch `canvas_items` + `expand`, deci se adaptează la orice raport de aspect |

## Controale

| Acțiune | Tastatură | Gamepad | Touch |
|---|---|---|---|
| Accelerație | W / ↑ | RT | GAZ |
| Frână / marșarier | S / ↓ | LT | FRÂNĂ |
| Direcție | A D / ← → | stick stânga | joystick / ◀ ▶ / înclinare |
| Frână de mână (drift) | Space | A | FRÂNĂ MÂNĂ |
| Nitro | Shift | B | NITRO |
| Repune mașina pe drum | R | Y | RESET |
| Schimbă camera | C | X | CAM |
| Pauză | Esc / P | Start | II |

Modul de direcție și afișarea controalelor tactile se schimbă din meniul principal.

## Structura proiectului

```
horizon-racer/
├── project.godot          renderer Mobile, landscape, autoload GameData
├── scenes/main.tscn       scena principală (un singur nod cu main.gd)
└── scripts/
    ├── main.gd            stările jocului: meniu, mod liber, cursă; lumină și mediu
    ├── game_data.gd       (autoload) mașini, bani, XP, niveluri, salvare, input map
    ├── world.gd           generarea lumii: teren, drumuri, coliziuni, vegetație, sat, rampe
    ├── mesh_builder.gd    utilitar pentru mesh-uri low-poly cu flat shading
    ├── car.gd             VehicleBody3D: fizică, cutie de viteze/RPM, model 3D, faruri
    ├── player_input.gd    tastatură + gamepad + touch → comenzile mașinii
    ├── ai_driver.gd       șoferul AI
    ├── path_tracker.gd    progresul pe circuit (pentru clasament)
    ├── race_manager.gd    logica cursei și recompensele
    ├── skill_tracker.gd   puncte de drift și sărituri
    ├── chase_camera.gd    camera
    ├── day_night.gd       ciclul zi/noapte
    ├── engine_audio.gd    sunetul de motor sintetizat
    ├── hud.gd, gauge.gd, minimap.gd, touch_controls.gd, menu.gd, ui_theme.gd   interfața
```

## Export pe Android

1. Editor → *Manage Export Templates* → descarcă template-urile.
2. Editor Settings → *Export → Android*: setează calea către Android SDK și un keystore de debug.
3. Project → Export → Add… → **Android**. Orientarea e deja landscape din setările proiectului. Pentru `.apk` de test bifează *Export With Debug*.
4. Pentru iOS procesul e asemănător (Xcode pe macOS).

## Reglaje rapide

- **Mașini noi sau echilibrare:** editează lista `CARS` din `scripts/game_data.gd`. `accel` și `handling` sunt valori între 0 și 1, `max_speed` e în km/h.
- **Recompense:** `REWARD_MONEY` și `REWARD_XP` în `race_manager.gd`; multiplicatorii pe dificultate sunt în `game_data.gd`.
- **Durata zilei:** `cycle_minutes` în `day_night.gd`.
- **Harta:** forma circuitului e dată de formula din `World._make_roads()`, iar relieful de `_compute_height()`. Seed-ul e în `World.build()`.
- **Senzația de condus:** în `car.gd`, `grip` controlează aderența, `steer_max` unghiul maxim de virare, iar secțiunile „asistență drift” și „aerodinamică” reglează restul.
- **Înclinare inversată pe telefon:** schimbă semnul lui `acc.x` în `TouchControls._process()`.

## Limitări cunoscute (prototip)

- Mașinile sunt construite din cutii (low-poly). Le poți înlocui cu modele `.glb` puse sub nodul `Car`; fizica rămâne aceeași.
- Nu există sunete de coliziune sau muzică, doar motorul sintetizat.
- Există un singur circuit de cursă. Altele se pot adăuga refolosind `RaceManager` cu un alt `PackedVector3Array` de puncte.
