using UnityEditor;

namespace CricketGame.EditorTools
{
	/// <summary>
	/// Sets the Game view to a phone's shape every time Play starts: upright, or on its side if that was chosen last.
	/// Also lets builds turn with the phone.
	/// </summary>
	[InitializeOnLoad]
	public static class PortraitGameView
	{
		private const string Key = "cg_game_view_wide";

		static PortraitGameView()
		{
			EditorApplication.playModeStateChanged += s => { if (s == PlayModeStateChange.ExitingEditMode) Apply(); };
			EditorApplication.delayCall += AllowTurning;
			// once per Editor session, as soon as the windows exist
			if (!SessionState.GetBool("cg_portrait_view", false))
				EditorApplication.delayCall += () => { SessionState.SetBool("cg_portrait_view", true); Apply(); };
		}

		public static void AllowTurning()
		{
			if (PlayerSettings.defaultInterfaceOrientation == UIOrientation.AutoRotation && PlayerSettings.allowedAutorotateToLandscapeLeft && PlayerSettings.allowedAutorotateToLandscapeRight) return;
			PlayerSettings.defaultInterfaceOrientation = UIOrientation.AutoRotation;
			PlayerSettings.allowedAutorotateToPortrait = PlayerSettings.allowedAutorotateToLandscapeLeft = PlayerSettings.allowedAutorotateToLandscapeRight = true;
			PlayerSettings.allowedAutorotateToPortraitUpsideDown = false;
			AssetDatabase.SaveAssets();
		}

		[MenuItem("Cricket Game/Portrait Game View (1080x1920)")]
		public static void Portrait() { EditorPrefs.SetBool(Key, false); Apply(); }

		[MenuItem("Cricket Game/Landscape Game View (1920x1080)")]
		public static void Landscape() { EditorPrefs.SetBool(Key, true); Apply(); }

		public static void Apply()
		{
			if (UnityEngine.Application.isBatchMode) return;
			if (EditorPrefs.GetBool(Key, false)) PlayModeWindow.SetCustomRenderingResolution(1920, 1080, "Landscape 1920x1080");
			else PlayModeWindow.SetCustomRenderingResolution(1080, 1920, "Portrait 1080x1920");
		}
	}
}
