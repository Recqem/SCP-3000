using UnrealBuildTool;

public class ApexDriveEditorTarget : TargetRules
{
	public ApexDriveEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.AddRange(new[] { "ApexCore", "ApexGame" });
	}
}
