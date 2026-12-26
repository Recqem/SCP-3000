using UnrealBuildTool;

public class ApexGame : ModuleRules
{
	public ApexGame(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		bUseUnity = false; // каждый файл собирается сам по себе, как в проверках
		PublicDependencyModuleNames.AddRange(new[]
		{
			"Core", "CoreUObject", "Engine", "InputCore", "PhysicsCore", "ProceduralMeshComponent", "AudioMixer", "Niagara", "UMG", "CommonUI", "CommonInput", "ApexCore"
		});
		PrivateDependencyModuleNames.AddRange(new[] { "RHI", "RenderCore", "Slate", "SlateCore", "ApplicationCore" });
		if (Target.Platform == UnrealTargetPlatform.Win64)
		{
			PublicSystemLibraries.AddRange(new[] { "dinput8.lib", "dxguid.lib", "dxgi.lib" });
		}
	}
}
