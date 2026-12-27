using UnityEngine;
using UnityEngine.SceneManagement;
using CricketGame.Gameplay;

namespace CricketGame
{
	/// <summary>
	/// Smooth, cinematic camera that follows the active bowler during the run-up.
	/// - Pitch-aligned: the camera's heading comes from the pitch, not the bowler's body, so hip/shoulder
	///   rotation in the delivery stride no longer swings the camera
	/// - Bob-free: camera height is anchored to the ground, the subject is filtered (no stride bounce)
	/// - Critically damped position, look-point and FOV (velocity-continuous, never snaps)
	/// - Glides to a stop at the crease, eases into a telephoto zoom and tracks the released ball
	/// - Very subtle handheld sway for a broadcast feel
	/// </summary>
	[RequireComponent(typeof(Camera))]
	[DefaultExecutionOrder(1000)] // run after animation + PlayerAnimationController so we read the final pose
	public class BowlerFollowCamera : MonoBehaviour
	{
		[Header("Follow Target")]
		[SerializeField] private Transform target; // Runtime assigned; can be set manually for testing
		[SerializeField] private bool tryFindInitialBowler = true;
		[SerializeField] private bool searchWholeSceneIfMissing = true;
		[SerializeField, Tooltip("Auto-rescan scene when target is missing (e.g., spawned from editor)")] private bool rescanIfMissing = true;
		[SerializeField, Tooltip("Seconds between rescans when missing target")] private float rescanInterval = 0.5f;
		[SerializeField, Tooltip("Tags that mark bowler prefabs in the scene; searched first for target")] private string[] bowlerTags = new[] { "Fast Bowler", "Spin Bowler", "Medium Pace Bowler" };

		[Header("Framing / Field Center")]
		[SerializeField, Tooltip("Lock camera X to this world value so it stays centered between stumps (used when the pitch can't be resolved)")] private bool lockXToCenter = true;
		[SerializeField, Tooltip("World X coordinate for center line")] private float centerLineX = 0f;
		[SerializeField, Tooltip("Use the pitch direction for the camera heading instead of the bowler's facing")] private bool alignToPitch = true;
		[SerializeField, Range(0f, 1f), Tooltip("How much the camera drifts sideways with the bowler (0 = stays on the pitch centre line)")] private float lateralFollow = 0.3f;
		[SerializeField, Range(0f, 0.6f), Tooltip("How much the framing leans toward the batsman's stumps")] private float lookAhead = 0.18f;

		[Header("Follow Settings")]
		[SerializeField] private Vector3 followOffset = new Vector3(0f, 3.5f, -6.5f);
		[SerializeField] private Vector3 lookAtOffset = new Vector3(0f, 1.5f, 0f);
		[SerializeField, Tooltip("Time to reach target position; lower = snappier, higher = smoother")] private float positionDampTime = 0.18f;
		[SerializeField] private bool alignToLookAt = true;

		[Header("Initial Ease-In")]
		[SerializeField, Tooltip("Seconds of softer follow right after the camera starts following")] private float initialHardLockDuration = 0.25f;
		[SerializeField, Tooltip("Seconds to blend to the normal follow response")] private float smoothBlendDuration = 0.3f;

		[Header("Trigger Zoom")]
		[SerializeField, Tooltip("Enable zoom when the bowler hits the trigger box (camera stop event)")] private bool enableTriggerZoom = true;
		[SerializeField, Tooltip("Field of view to zoom into during the trigger event")] private float triggerZoomFieldOfView = 16f;
		[SerializeField, Tooltip("Approximate seconds to zoom in")] private float triggerZoomInDuration = 0.6f;
		[SerializeField, Tooltip("Seconds to hold at the trigger FOV before zooming back out")] private float triggerZoomHoldDuration = 2f;
		[SerializeField, Tooltip("Approximate seconds to zoom back out")] private float triggerZoomOutDuration = 0.6f;

		[Header("Ball Tracking")]
		[SerializeField, Tooltip("After the camera stops at the crease, turn to keep the released ball in frame")] private bool trackBallWhenPaused = true;
		[SerializeField, Range(0f, 1f), Tooltip("How much the frame follows the ball vs. staying on the stumps")] private float ballTrackWeight = 0.6f;
		[SerializeField, Tooltip("Seconds of smoothing on the ball-tracking look point")] private float ballTrackSmoothTime = 0.3f;

		[Header("Cinematic Smoothing")]
		[SerializeField, Tooltip("Smoothing of the bowler's ground position (tiny: only removes per-frame noise)")] private float subjectSmoothTime = 0.04f;
		[SerializeField, Tooltip("How tightly the camera stays locked behind the bowler along the pitch. Small = the bowler stays steady on screen and his stride matches the ground")] private float alongSmoothTime = 0.05f;
		[SerializeField, Tooltip("Smoothing of the point the camera looks at")] private float lookSmoothTime = 0.07f;
		[SerializeField, Tooltip("How fast the camera glides to a stop at the crease")] private float stopDeceleration = 6f;
		[SerializeField, Tooltip("Max speed carried into the glide-to-stop (prevents overshooting the bowler)")] private float maxGlideSpeed = 6f;
		[SerializeField, Tooltip("Degrees of very subtle handheld sway (0 = off)")] private float handheldSway = 0f;
		[SerializeField] private float handheldFrequency = 0.3f;

		[Header("Performance")]
		[SerializeField, Tooltip("Disable updates if target becomes too far (saves CPU). 0 = disabled")] private float maxFollowDistance = 0f;

		// Internal state
		private Transform cachedTransform;
		private Camera cameraComponent;
		private float originalFieldOfView;
		private bool hasOriginalFieldOfView;
		private float followEnableTime;
		private float nextRescanTime;
		private bool followPaused;

		private Vector3 rigPosition;     // camera position before sway
		private Vector3 velocityRef;
		private float alongVelocity, lateralVelocity, heightVelocity;
		private Quaternion baseRotation = Quaternion.identity; // fixed camera rotation (when not aligning to a look point), never includes sway
		private Quaternion lastAppliedRotation = Quaternion.identity;
		private bool hasBaseRotation;
		private Vector3 filteredSubject;
		private Vector3 subjectVelocity;
		private Vector3 smoothedForward = Vector3.forward;
		private Vector3 smoothedLookPoint;
		private Vector3 lookVelocity;
		private bool subjectInitialised;
		private GameObject trackedBall;
		private Animator targetAnimator; // humanoid: follow the body centre of mass, which moves smoothly (the root transform surges every stride)

		private bool zoomActive;
		private float zoomStartTime;
		private float fovVelocity;

		// Home position storage for reset functionality
		private Vector3 homePosition;
		private Quaternion homeRotation;
		private bool hasHomePosition;

		private void Awake()
		{
			cachedTransform = transform;
			rigPosition = cachedTransform.position;
			smoothedLookPoint = cachedTransform.position + cachedTransform.forward * 10f;
			cameraComponent = GetComponent<Camera>();
			if (cameraComponent != null)
			{
				originalFieldOfView = cameraComponent.fieldOfView;
				hasOriginalFieldOfView = true;
			}
		}

		private void OnEnable()
		{
			BowlerEvents.OnBowlerReady += HandleBowlerReady;
			BowlerEvents.OnBowlerStopFollow += HandleStopFollowing;
			BowlerEvents.OnBallReleased += HandleBallReleased;
			if (cachedTransform == null) cachedTransform = transform;
			rigPosition = cachedTransform.position;
			SceneManager.activeSceneChanged += HandleSceneChanged;
		}

		private void OnDisable()
		{
			BowlerEvents.OnBowlerReady -= HandleBowlerReady;
			BowlerEvents.OnBowlerStopFollow -= HandleStopFollowing;
			BowlerEvents.OnBallReleased -= HandleBallReleased;
			SceneManager.activeSceneChanged -= HandleSceneChanged;
			zoomActive = false;
			RestoreOriginalFieldOfView();
		}

		private void Start()
		{
			if (tryFindInitialBowler && target == null)
			{
				TryFindInitialBowler();
			}
			followEnableTime = Time.time;
		}

		private void Update()
		{
			// Legacy P-key flow (the BowlingSession handles input when present)
			if (followPaused && !GameplayInputGate.ManagedBySession && Input.GetKeyDown(KeyCode.P))
			{
				ResumeFollowing();
				BowlerEvents.NotifyNextBallReady();
			}
		}

		/// <summary>Ground position of the bowler: body centre of mass for humanoids, else the root.</summary>
		private Vector3 SubjectPosition()
		{
			Vector3 p = target.position;
			if (targetAnimator != null && targetAnimator.isHuman && targetAnimator.isActiveAndEnabled)
			{
				Vector3 com = CricketGame.Gameplay.BowlerAnimationPolish.BodyPosition(targetAnimator);
				p.x = com.x;
				p.z = com.z;
			}
			return p;
		}

		private static PitchGeometry CurrentPitch()
		{
			var session = BowlingSession.Instance;
			var pitch = session != null ? session.Pitch : null;
			return pitch != null && pitch.IsValid ? pitch : null;
		}

		private void LateUpdate()
		{
			float dt = Time.deltaTime;
			if (dt <= 0f) return;

			// Another script rotated us (home pose / state reset): that becomes the new base rotation
			if (!hasBaseRotation || Quaternion.Angle(cachedTransform.rotation, lastAppliedRotation) > 0.5f)
			{
				baseRotation = cachedTransform.rotation;
				hasBaseRotation = true;
			}

			// Another script moved us (state reset / home pose): adopt it so we never fight it
			if ((cachedTransform.position - rigPosition).sqrMagnitude > 0.25f)
			{
				rigPosition = cachedTransform.position;
				velocityRef = Vector3.zero;
				alongVelocity = lateralVelocity = heightVelocity = 0f;
			}

			UpdateFieldOfView(dt);

			if (followPaused)
			{
				UpdatePaused(dt);
				ApplyPose();
				return;
			}

			if (target == null)
			{
				if (rescanIfMissing && searchWholeSceneIfMissing && Time.time >= nextRescanTime)
				{
					nextRescanTime = Time.time + rescanInterval;
					TryFindInitialBowler();
				}
				return;
			}

			if (maxFollowDistance > 0f && (rigPosition - target.position).sqrMagnitude > maxFollowDistance * maxFollowDistance)
			{
				return;
			}

			PitchGeometry pitch = alignToPitch ? CurrentPitch() : null;

			// 1) Filter the bowler's ground position (root-motion noise); height is ignored entirely so
			//    the stride bounce never reaches the camera.
			Vector3 raw = SubjectPosition();
			if (!subjectInitialised) ResetSubjectFilter(raw);
			filteredSubject = Vector3.SmoothDamp(filteredSubject, new Vector3(raw.x, 0f, raw.z), ref subjectVelocity, subjectSmoothTime, Mathf.Infinity, dt);
			float groundY = pitch != null ? pitch.GroundY : raw.y;
			Vector3 subject = new Vector3(filteredSubject.x, groundY, filteredSubject.z);

			// 2) Camera heading: pitch direction (stable) or the bowler's smoothed facing (fallback)
			Vector3 heading;
			if (pitch != null)
			{
				heading = pitch.Forward;
			}
			else
			{
				Vector3 fwd = target.forward;
				fwd.y = 0f;
				if (fwd.sqrMagnitude > 0.0001f)
				{
					smoothedForward = Vector3.Slerp(smoothedForward, fwd.normalized, 1f - Mathf.Exp(-4f * dt)).normalized;
				}
				heading = smoothedForward;
			}
			Quaternion yaw = Quaternion.LookRotation(heading, Vector3.up);

			// 3) Desired camera position behind the bowler, pulled toward the pitch centre line
			Vector3 desiredPos = subject + yaw * followOffset;
			Vector3 lookTarget = subject + lookAtOffset;
			if (pitch != null)
			{
				float lateral = pitch.Lateral(subject);
				// a tall screen is narrow: stay behind him, or he is cut off at the edge
				float side = CameraViewManager.Tall ? Mathf.Max(lateralFollow, 0.8f) : lateralFollow;
				Vector3 toCentre = -pitch.Right * (lateral * (1f - side));
				desiredPos += toCentre;
				lookTarget += toCentre * 0.85f;
				desiredPos.y = pitch.GroundY + followOffset.y;

				// Lean the framing slightly toward the far stumps, like a TV run-up shot
				Vector3 farStumps = pitch.BatsmanEnd + Vector3.up * (lookAtOffset.y * 0.6f);
				lookTarget = Vector3.Lerp(lookTarget, farStumps, CameraViewManager.Tall ? Mathf.Min(lookAhead, 0.06f) : lookAhead);
			}
			else if (lockXToCenter)
			{
				desiredPos.x = centerLineX;
				lookTarget.x = centerLineX;
			}

			// 4) Critically damped follow with a soft ease-in after (re)starting
			float sinceEnable = Time.time - followEnableTime;
			float ease = Mathf.Clamp01(sinceEnable / Mathf.Max(0.01f, initialHardLockDuration + smoothBlendDuration));
			ease = ease * ease * (3f - 2f * ease);
			float easeMul = Mathf.Lerp(3f, 1f, ease);
			float smoothTime = positionDampTime * easeMul;
			if (pitch != null)
			{
				// Work in pitch space: lock tightly along the run-up (the bowler stays steady on screen and
				// every stride of the animation reads against the ground), smooth only sideways/height.
				Vector3 origin = pitch.BowlerEnd;
				Vector3 fromOrigin = rigPosition - origin;
				Vector3 toDesired = desiredPos - origin;
				float along = Mathf.SmoothDamp(Vector3.Dot(fromOrigin, pitch.Forward), Vector3.Dot(toDesired, pitch.Forward), ref alongVelocity, alongSmoothTime * easeMul, Mathf.Infinity, dt);
				float lateral = Mathf.SmoothDamp(Vector3.Dot(fromOrigin, pitch.Right), Vector3.Dot(toDesired, pitch.Right), ref lateralVelocity, smoothTime, Mathf.Infinity, dt);
				float height = Mathf.SmoothDamp(rigPosition.y, desiredPos.y, ref heightVelocity, smoothTime, Mathf.Infinity, dt);
				rigPosition = origin + pitch.Forward * along + pitch.Right * lateral;
				rigPosition.y = height;
				velocityRef = pitch.Forward * alongVelocity + pitch.Right * lateralVelocity + Vector3.up * heightVelocity;
			}
			else
			{
				rigPosition = Vector3.SmoothDamp(rigPosition, desiredPos, ref velocityRef, smoothTime, Mathf.Infinity, dt);
			}

			if (alignToLookAt)
			{
				smoothedLookPoint = Vector3.SmoothDamp(smoothedLookPoint, lookTarget, ref lookVelocity, lookSmoothTime, Mathf.Infinity, dt);
			}
			ApplyPose();
		}

		/// <summary>
		/// After the bowler hits the crease trigger: glide to a stop (no hard freeze) and keep the
		/// released ball in frame without twitching.
		/// </summary>
		private void UpdatePaused(float dt)
		{
			if (velocityRef.sqrMagnitude > 0.000001f)
			{
				velocityRef = Vector3.ClampMagnitude(velocityRef, maxGlideSpeed);
				rigPosition += velocityRef * dt;
				velocityRef *= Mathf.Exp(-stopDeceleration * dt);
			}

			if (trackBallWhenPaused && trackedBall != null && trackedBall.activeInHierarchy)
			{
				Vector3 ball = trackedBall.transform.position;
				PitchGeometry pitch = CurrentPitch();
				Vector3 anchor = pitch != null ? pitch.BatsmanEnd + Vector3.up * (0.6f * pitch.Unit) : ball;
				// Only follow the ball while it is in front of the camera
				bool inFront = Vector3.Dot(ball - rigPosition, cachedTransform.forward) > 0.5f;
				Vector3 goal = inFront ? Vector3.Lerp(anchor, ball, ballTrackWeight) : smoothedLookPoint;
				// Pan with the ball but barely tilt: following its bounce up and down made the frame bob
				if (inFront) goal.y = Mathf.Lerp(anchor.y, ball.y, 0.12f);
				smoothedLookPoint = Vector3.SmoothDamp(smoothedLookPoint, goal, ref lookVelocity, ballTrackSmoothTime, Mathf.Infinity, dt);
			}
			else
			{
				lookVelocity *= Mathf.Exp(-stopDeceleration * dt);
				smoothedLookPoint += lookVelocity * dt;
			}
		}

		private void ApplyPose()
		{
			// Sway is layered on a clean base each frame, so it can never accumulate into drift
			Quaternion rot = baseRotation;
			Vector3 toTarget = smoothedLookPoint - rigPosition;
			bool lookMode = alignToLookAt || (followPaused && trackBallWhenPaused);
			if (lookMode && toTarget.sqrMagnitude > 0.0001f)
			{
				rot = Quaternion.LookRotation(toTarget.normalized, Vector3.up);
			}

			if (handheldSway > 0f)
			{
				float t = Time.time * handheldFrequency;
				float lens = cameraComponent != null ? Mathf.Clamp01(cameraComponent.fieldOfView / 45f) : 1f;
				float amp = handheldSway * lens; // telephoto stays steady
				rot *= Quaternion.Euler(
					(Mathf.PerlinNoise(t, 0.31f) - 0.5f) * 2f * amp,
					(Mathf.PerlinNoise(0.67f, t) - 0.5f) * 2f * amp,
					(Mathf.PerlinNoise(t * 0.6f, 4.2f) - 0.5f) * amp);
			}

			cachedTransform.SetPositionAndRotation(rigPosition, rot);
			lastAppliedRotation = rot;
		}

		private void UpdateFieldOfView(float dt)
		{
			if (cameraComponent == null || !hasOriginalFieldOfView) return;

			float goal = originalFieldOfView;
			float smooth = Mathf.Max(0.05f, triggerZoomOutDuration * 0.4f);
			if (zoomActive)
			{
				float t = Time.time - zoomStartTime;
				if (t < triggerZoomInDuration + triggerZoomHoldDuration)
				{
					goal = Mathf.Clamp(triggerZoomFieldOfView, 5f, 179f);
					smooth = Mathf.Max(0.05f, triggerZoomInDuration * 0.4f);
				}
				else if (t > triggerZoomInDuration + triggerZoomHoldDuration + triggerZoomOutDuration * 3f)
				{
					zoomActive = false;
				}
			}
			cameraComponent.fieldOfView = Mathf.SmoothDamp(cameraComponent.fieldOfView, goal, ref fovVelocity, smooth, Mathf.Infinity, dt);
		}

		private void ResetSubjectFilter(Vector3 subjectPos)
		{
			filteredSubject = new Vector3(subjectPos.x, 0f, subjectPos.z);
			subjectVelocity = Vector3.zero;
			Vector3 fwd = target != null ? target.forward : Vector3.forward;
			fwd.y = 0f;
			smoothedForward = fwd.sqrMagnitude > 0.0001f ? fwd.normalized : Vector3.forward;

			// Start the look point where the camera is currently looking, so there is no jump
			Vector3 look = subjectPos + lookAtOffset;
			float d = Vector3.Distance(cachedTransform.position, look);
			smoothedLookPoint = cachedTransform.position + cachedTransform.forward * Mathf.Max(1f, d);
			lookVelocity = Vector3.zero;
			rigPosition = cachedTransform.position;
			subjectInitialised = true;
		}

		private void HandleBowlerReady(Transform newBowlerRoot)
		{
			SetTarget(newBowlerRoot);
		}

		private void HandleBallReleased(GameObject ball)
		{
			trackedBall = ball;
		}

		private void HandleStopFollowing()
		{
			StartTriggerZoom();
			PauseFollowing();
		}

		private void HandleSceneChanged(Scene a, Scene b)
		{
			nextRescanTime = 0f;
		}

		/// <summary>Manually set the follow target (safe at runtime).</summary>
		public void SetTarget(Transform newTarget)
		{
			target = newTarget;
			targetAnimator = newTarget != null ? newTarget.GetComponentInChildren<Animator>() : null;
			velocityRef = Vector3.zero;
			alongVelocity = lateralVelocity = heightVelocity = 0f;
			subjectInitialised = false;
			followEnableTime = Time.time;
		}

		/// <summary>Stop following the current target immediately.</summary>
		public void StopFollowing()
		{
			target = null;
		}

		/// <summary>Pause following without losing the current target.</summary>
		public void PauseFollowing()
		{
			followPaused = true;
			if (!alignToLookAt)
			{
				// Hand over from the fixed rotation to ball tracking without a jump
				smoothedLookPoint = rigPosition + baseRotation * Vector3.forward * 12f;
				lookVelocity = Vector3.zero;
			}
		}

		/// <summary>Resume following the current target.</summary>
		public void ResumeFollowing()
		{
			followPaused = false;
			trackedBall = null;
			subjectInitialised = false;
			followEnableTime = Time.time;
			zoomActive = false; // FOV eases back out instead of snapping
		}

		[ContextMenu("Rescan For Bowler")]
		public void RequestRetarget()
		{
			TryFindInitialBowler();
		}

		/// <summary>Finds a bowler instance in the scene by tag.</summary>
		private void TryFindInitialBowler()
		{
			if (bowlerTags == null) return;
			for (int t = 0; t < bowlerTags.Length; t++)
			{
				string tag = bowlerTags[t];
				if (string.IsNullOrEmpty(tag)) continue;
				try
				{
					var candidates = GameObject.FindGameObjectsWithTag(tag);
					for (int i = 0; i < candidates.Length; i++)
					{
						var go = candidates[i];
						if (go != null && go.activeInHierarchy)
						{
							SetTarget(go.transform);
							return;
						}
					}
				}
				catch (UnityException)
				{
					// Tag not defined in project; skip safely
				}
			}
		}

		/// <summary>Capture current camera pose as home position for reset.</summary>
		public void CaptureCurrentAsHome()
		{
			homePosition = cachedTransform.position;
			homeRotation = cachedTransform.rotation;
			hasHomePosition = true;
		}

		/// <summary>Reset camera to home position (hard cut for a new ball).</summary>
		public void ResetToHome()
		{
			if (hasHomePosition)
			{
				cachedTransform.SetPositionAndRotation(homePosition, homeRotation);
				rigPosition = homePosition;
				velocityRef = Vector3.zero;
				alongVelocity = lateralVelocity = heightVelocity = 0f;
				subjectInitialised = false;
			}
			zoomActive = false;
			fovVelocity = 0f;
			RestoreOriginalFieldOfView();
		}

		private void StartTriggerZoom()
		{
			if (!enableTriggerZoom || cameraComponent == null || !hasOriginalFieldOfView) return;
			if (Mathf.Approximately(triggerZoomFieldOfView, originalFieldOfView)) return;
			zoomActive = true;
			zoomStartTime = Time.time;
		}

		private void RestoreOriginalFieldOfView()
		{
			if (cameraComponent != null && hasOriginalFieldOfView)
			{
				cameraComponent.fieldOfView = originalFieldOfView;
			}
		}
	}
}
