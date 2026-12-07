using UnityEngine;
using TMPro;
using CricketGame.Core;

namespace CricketGame.GameplayStates
{
	/// <summary>
	/// Failed state - shows "TIMEOUT" message.
	/// Can transition to menu or restart gameplay.
	/// </summary>
	public class FailedState : MonoBehaviour, IGameState
	{
		[Header("UI Settings")]
		[SerializeField] private TextMeshProUGUI timeoutText;
		[SerializeField] private float displayDuration = 3f;
		[SerializeField] private bool autoReturnToMenu = false;
		[Tooltip("Camera kept on while TIMEOUT is shown (auto-finds 'Pitch Cam')")]
		[SerializeField] private Camera fallbackCamera;

		private GameStateMachine stateMachine;
		private float elapsedTime;

		public string StateName => "Failed";

		public void OnEnter()
		{
			stateMachine = GetComponent<GameStateMachine>();
			elapsedTime = 0f;
			
			if (stateMachine != null && stateMachine.IsTransitioning())
			{
				stateMachine.ForceResetTransition();
			}
			StopAllCoroutines();

			// Show timeout message
			if (timeoutText != null)
			{
				timeoutText.text = "TIMEOUT";
				timeoutText.gameObject.SetActive(true);
			}
		}

		public void OnUpdate()
		{
			elapsedTime += Time.deltaTime;

			// PitchCam switches its camera off when it exits into this state, which left nothing
			// rendering ("No cameras rendering"). Keep the pitch view visible behind the TIMEOUT text.
			if (fallbackCamera == null)
			{
				foreach (var cam in Resources.FindObjectsOfTypeAll<Camera>())
				{
					if (cam != null && cam.gameObject.scene.IsValid() && cam.gameObject.name.Contains("Pitch Cam"))
					{
						fallbackCamera = cam;
						break;
					}
				}
			}
			if (fallbackCamera != null && !fallbackCamera.gameObject.activeSelf)
			{
				fallbackCamera.gameObject.SetActive(true);
			}

			// Return to PitchCam after displayDuration or when user presses P
			if (elapsedTime >= displayDuration || Input.GetKeyDown(KeyCode.P))
			{
				if (stateMachine != null)
				{
					stateMachine.TransitionToStateImmediate("PitchCam");
				}
			}
		}

		public void OnExit()
		{
			StopAllCoroutines();
			if (stateMachine != null && stateMachine.IsTransitioning())
			{
				stateMachine.ForceResetTransition();
			}

			// Hide timeout message
			if (timeoutText != null)
			{
				timeoutText.gameObject.SetActive(false);
			}
		}
	}
}

