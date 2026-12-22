using UnrealBuildTool;

// Чистый C++ без зависимостей от движка: тот же код собирается в Tests/ обычным CMake.
public class ApexCore : ModuleRules
{
	public ApexCore(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.NoPCHs;
		bUseUnity = false;
		PublicDependencyModuleNames.Add("Core");
	}
}
