using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace CricketGame.EditorTools
{
	/// <summary>
	/// On some Intel graphics chips the Editor draws a white Game view while Android is the active platform
	/// (Direct3D 11 with half precision shaders). Play on the Windows platform and switch to Android to build.
	/// </summary>
	[InitializeOnLoad]
	public static class PlatformSwitch
	{
		static PlatformSwitch()
		{
			EditorApplication.playModeStateChanged += s =>
			{
				if (s == PlayModeStateChange.EnteredPlayMode && EditorUserBuildSettings.activeBuildTarget == BuildTarget.Android
					&& SystemInfo.graphicsDeviceType == GraphicsDeviceType.Direct3D11 && SystemInfo.graphicsDeviceVendorID == 0x8086)
					Debug.LogWarning("If the Game view turns white, stop Play and choose Cricket Game > Platform > Windows (play in Editor).");
			};
		}

		[MenuItem("Cricket Game/Platform/Windows (play in Editor)")]
		public static void Windows() => EditorUserBuildSettings.SwitchActiveBuildTarget(BuildTargetGroup.Standalone, BuildTarget.StandaloneWindows64);

		[MenuItem("Cricket Game/Platform/Android (build APK)")]
		public static void Android() => EditorUserBuildSettings.SwitchActiveBuildTarget(BuildTargetGroup.Android, BuildTarget.Android);

		[MenuItem("Cricket Game/Platform/Windows (play in Editor)", true)]
		[MenuItem("Cricket Game/Platform/Android (build APK)", true)]
		private static bool CanSwitch() => !EditorApplication.isPlayingOrWillChangePlaymode;
	}
}
