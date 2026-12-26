using UnrealBuildTool;

public class ApexDriveTarget : TargetRules
{
	public ApexDriveTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.AddRange(new[] { "ApexCore", "ApexGame" });
	}
}
