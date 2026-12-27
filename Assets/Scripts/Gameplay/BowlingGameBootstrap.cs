using UnityEngine;
using UnityEngine.SceneManagement;
using CricketGame.UI;

namespace CricketGame.Gameplay
{
	/// <summary>
	/// Automatically adds the bowling game systems (session, environment, cameras, match, menus)
	/// to any scene that contains a BowlingController. No manual scene setup required.
	/// To customise settings, add a GameObject with these components to the scene yourself - the
	/// bootstrap will detect the existing BowlingSession and skip creation.
	/// </summary>
	public static class BowlingGameBootstrap
	{
		[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
		private static void Init()
		{
			SceneManager.sceneLoaded -= OnSceneLoaded;
			SceneManager.sceneLoaded += OnSceneLoaded;
			TryCreate();
		}

		private static void OnSceneLoaded(Scene scene, LoadSceneMode mode)
		{
			TryCreate();
		}

		private static void TryCreate()
		{
			if (BowlingSession.Instance != null) return;
			if (Object.FindAnyObjectByType<BowlingController>() == null) return;

			var go = new GameObject("[BOWLING GAME SYSTEMS]");
			go.AddComponent<BowlingSession>();
			go.AddComponent<EnvironmentDirector>();
			go.AddComponent<CameraViewManager>();
			go.AddComponent<Audio.GameAudio>();
			go.AddComponent<Match.MatchManager>();
			go.AddComponent<MatchHud>();
			go.AddComponent<MenuUI>();
			MobileSetup.Apply();
		}
	}
}
