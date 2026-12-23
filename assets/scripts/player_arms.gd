@tool
extends Node3D
## First-person arms. Put this scene under the Camera3D with an identity transform (origin = eye, forward = -Z).
## 0 = full detail ... 2 = lowest. The arms are always close, so the level is chosen by quality, not by distance.
@export_range(0, 2) var lod := 0: set = set_lod
## The flashlight is hidden by the clips that need an empty left hand.
@export var flashlight_in_hand := true
const EMPTY_LEFT := ["IdleEmpty", "TurnValveEnter", "TurnValve", "TurnValveExit", "CheckWatch"]
@onready var anim: AnimationPlayer = find_children("*", "AnimationPlayer", true, false)[0]

func _ready() -> void:
	set_lod(lod)
	if not Engine.is_editor_hint():
		play("Idle" if flashlight_in_hand else "IdleEmpty", 0.0)

func play(clip: String, blend := 0.12, speed := 1.0) -> void:
	$FlashlightSocket.visible = flashlight_in_hand and not clip in EMPTY_LEFT
	anim.play(clip, blend, speed)

func set_lod(v: int) -> void:
	lod = v
	for m in find_children("Arm_*", "MeshInstance3D", true, false):
		m.visible = String(m.name).ends_with("LOD%d" % lod)
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
