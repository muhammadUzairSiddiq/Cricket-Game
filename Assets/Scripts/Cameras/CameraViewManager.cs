using System;
using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace CricketGame.Gameplay
{
	public enum CameraView
	{
		Auto,       // TV-style director: run-up dolly -> behind-the-arm telephoto -> ball tracking -> wicket close-up
		Bowler,     // classic behind-the-bowler follow camera (BowlerFollowCamera)
		Batsman,    // striker's eye line at the batting crease
		WicketKeeper, // keeper's eye line behind the striker's stumps: stumps in shot, bowler running in
		Broadcast,  // end-on telephoto from behind the bowler's arm
		SideOn,     // square-of-the-wicket camera panning with the action
		Stump       // low stump-cam at the batsman's wicket
	}

	/// <summary>
	/// Cinematic, broadcast-style camera system for the run-up and delivery (CameraFollow + Bowling states).
	/// - One "Director" camera driven by a critically-damped rig (position, look-point and FOV are all
	///   SmoothDamp'ed, so motion is velocity-continuous with no snapping or jitter)
	/// - Smooth blends when the player changes view, hard cuts for TV-director shot changes
	/// - Ball tracking with velocity lead, subtle handheld sway scaled by lens length
	/// - "Bowler" view uses the existing BowlerFollowCamera
	/// </summary>
	[DefaultExecutionOrder(1000)]
	public class CameraViewManager : MonoBehaviour
	{
		public static CameraViewManager Instance { get; private set; }

		public event Action<CameraView> ViewChanged;

		[Header("View")]
		[SerializeField] private CameraView startView = CameraView.Auto;

		[Header("Rig Smoothing (seconds)")]
		[SerializeField] private float positionSmoothTime = 0.28f;
		[SerializeField] private float lookSmoothTime = 0.12f;
		[SerializeField] private float fovSmoothTime = 0.35f;
		[SerializeField] private float viewBlendDuration = 0.8f;

		[Header("Handheld Sway")]
		[SerializeField, Tooltip("Degrees of gentle camera sway (scaled down on long lenses)")] private float swayAmount = 0f;
		[SerializeField] private float swayFrequency = 0.35f;

		[Header("Lenses (FOV)")]
		[SerializeField] private float markFov = 40f;
		[SerializeField] private float runUpFov = 34f;
		[SerializeField] private float behindArmFov = 11f;
		[SerializeField] private float batsmanFov = 30f;
		[SerializeField] private float sideOnFov = 20f;
		[SerializeField] private float stumpFov = 50f;
		[SerializeField] private float keeperFov = 36f;
		[SerializeField] private float wicketFov = 22f;
		[SerializeField] private float pitchCamFov = 30f;

		public CameraView Current { get; private set; }
		public static readonly CameraView[] AllViews = (CameraView[])Enum.GetValues(typeof(CameraView));

		private enum Shot { None, Mark, RunUp, BehindArm, WicketCloseUp }

		private Camera followCam;
		private Camera directorCam;
		private Transform directorTransform;
		private bool directorActive;
		private BowlingSession session;

		private bool wasSuspended;

		// Rig state
		private Vector3 rigPos, rigPosVel;
		private Vector3 rigLook, rigLookVel;
		private float rigFov, rigFovVel;
		private float blendUntil;

		// Subject tracking
		private Vector3 bowlerFiltered, bowlerVel;
		private bool bowlerFilterInit;
		private GameObject trackedBall;
		private Vector3 lastBallPos, ballVelocity;
		private bool ballVelInit;

		// Auto director
		private Shot shot = Shot.None;
		private float shotStartTime;
		private bool reachedCrease;
		private bool wicketThisBall;
		private float wicketTime;
		private string lastState = "";

		private void Awake()
		{
			Instance = this;
			Current = startView;
		}

		private void OnEnable()
		{
			BowlerEvents.OnBowlerStopFollow += HandleReachedCrease;
			BowlerEvents.OnBallReleased += HandleBallReleased;
			BowlerEvents.OnWicketBroken += HandleWicket;
		}

		private void OnDisable()
		{
			BowlerEvents.OnBowlerStopFollow -= HandleReachedCrease;
			BowlerEvents.OnBallReleased -= HandleBallReleased;
			BowlerEvents.OnWicketBroken -= HandleWicket;
		}

		private void OnDestroy()
		{
			if (Instance == this) Instance = null;
			if (directorCam != null) Destroy(directorCam.gameObject);
		}

		private void Start()
		{
			session = BowlingSession.Instance;
			EnsureCameras();
		}

		public static string ViewName(CameraView view)
		{
			switch (view)
			{
				case CameraView.Auto: return "AUTO TV";
				case CameraView.Bowler: return "BOWLER";
				case CameraView.Batsman: return "BATSMAN";
				case CameraView.WicketKeeper: return "KEEPER";
				case CameraView.Broadcast: return "BEHIND ARM";
				case CameraView.SideOn: return "SIDE-ON";
				case CameraView.Stump: return "STUMP CAM";
				default: return view.ToString().ToUpperInvariant();
			}
		}

		public void SetView(CameraView view)
		{
			if (Current == view) return;
			Current = view;
			blendUntil = Time.time + viewBlendDuration; // smooth glide into the new angle
			ViewChanged?.Invoke(view);
		}

		public void NextView()
		{
			int i = Array.IndexOf(AllViews, Current);
			SetView(AllViews[(i + 1) % AllViews.Length]);
		}

		// =====================================================================
		// Events
		// =====================================================================

		private void HandleReachedCrease()
		{
			reachedCrease = true;
		}

		private void HandleBallReleased(GameObject ball)
		{
			BallVisuals.Apply(ball);
			SetTargetMarkerVisible(false);
			trackedBall = ball;
			ballVelInit = false;
			reachedCrease = true;
		}

		// Broadcast look: the aiming ring is a planning aid, so hide it while the ball is live.
		private bool targetHidden;
		private void SetTargetMarkerVisible(bool visible)
		{
			GameObject target = null;
			try { target = GameObject.FindWithTag("Target"); } catch { }
			if (target == null) return;
			foreach (var r in target.GetComponentsInChildren<Renderer>(true)) r.enabled = visible;
			foreach (var ps in target.GetComponentsInChildren<ParticleSystem>(true))
			{
				if (visible) ps.Play(true); else ps.Clear(true);
			}
			targetHidden = !visible;
		}

		private void HandleWicket(WicketBreakingSystem wicket)
		{
			if (!wicketThisBall)
			{
				wicketThisBall = true;
				wicketTime = Time.time;
			}
		}

		// =====================================================================
		// Camera setup
		// =====================================================================

		private void EnsureCameras()
		{
			if (session == null) session = BowlingSession.Instance;
			if (followCam == null && session != null && session.FollowCamera != null)
			{
				followCam = session.FollowCamera.GetComponent<Camera>();
			}
			if (directorCam != null || followCam == null) return;

			var go = new GameObject("Director Cam (Cinematic)");
			go.transform.SetParent(followCam.transform.parent, false);
			directorTransform = go.transform;
			directorCam = go.AddComponent<Camera>();
			directorCam.CopyFrom(followCam);
			directorCam.nearClipPlane = 0.05f;

			// Keep post-processing / AA identical to the gameplay camera
			var srcData = followCam.GetComponent<UniversalAdditionalCameraData>();
			var dstData = go.AddComponent<UniversalAdditionalCameraData>();
			if (srcData != null)
			{
				dstData.renderPostProcessing = srcData.renderPostProcessing;
				dstData.antialiasing = srcData.antialiasing;
				dstData.antialiasingQuality = srcData.antialiasingQuality;
				dstData.renderShadows = srcData.renderShadows;
				dstData.dithering = srcData.dithering;
			}
			directorCam.enabled = false;
		}

		// =====================================================================
		// Main loop
		// =====================================================================

		/// <summary>True while MatchCamera owns the screen (menu, batting, following a hit).</summary>
		public static bool Suspended;
		/// <summary>Keeps the aiming ring hidden, e.g. while the player bats.</summary>
		public static bool HideTarget;

		private void LateUpdate()
		{
			if (session == null)
			{
				session = BowlingSession.Instance;
				if (session == null) return;
			}
			EnsureCameras();
			if (directorCam == null || followCam == null) return;

			string state = session.State;
			if (state != lastState)
			{
				OnStateChanged(lastState, state);
				lastState = state;
			}
			if (HideTarget) { if (!targetHidden || state == "PitchCam") SetTargetMarkerVisible(false); }
			if (state == "PitchCam") { PosePitchCam(session.Pitch); if (targetHidden && !HideTarget) SetTargetMarkerVisible(true); }

			if (Suspended)
			{
				directorCam.enabled = false;
				followCam.enabled = false;
				directorActive = false;
				wasSuspended = true;
				return;
			}
			if (wasSuspended) { wasSuspended = false; followCam.enabled = true; }

			bool gameplayState = state == "CameraFollow" || state == "Bowling";
			bool wantDirector = gameplayState && Current != CameraView.Bowler && followCam.gameObject.activeInHierarchy;

			if (wantDirector != directorActive)
			{
				directorActive = wantDirector;
				directorCam.enabled = wantDirector;
				followCam.enabled = !wantDirector;
				if (wantDirector)
				{
					// Start from where the gameplay camera is, then glide to the shot
					rigPos = followCam.transform.position;
					rigLook = rigPos + followCam.transform.forward * 10f;
					rigFov = followCam.fieldOfView;
					rigPosVel = rigLookVel = Vector3.zero;
					rigFovVel = 0f;
					blendUntil = Time.time + viewBlendDuration;
					bowlerFilterInit = false;
				}
			}

			if (directorActive)
			{
				UpdateTracking(Time.deltaTime);
				UpdateRig(Time.deltaTime);
			}
		}

		private void OnStateChanged(string previous, string current)
		{
			if (current == "CameraFollow" || current == "PitchCam")
			{
				// New ball
				reachedCrease = false;
				wicketThisBall = false;
				trackedBall = null;
				shot = Shot.None;
				bowlerFilterInit = false;
			}
		}

		private void UpdateTracking(float dt)
		{
			if (dt <= 0f) return;

			GameObject bowler = session.CurrentBowler;
			if (bowler != null)
			{
				Vector3 p = bowler.transform.position;
				var bowlerAnim = bowler.GetComponent<Animator>();
				if (bowlerAnim != null && bowlerAnim.isHuman && bowlerAnim.isActiveAndEnabled)
				{
					// Body centre of mass moves smoothly; the root transform surges every stride
					Vector3 com = BowlerAnimationPolish.BodyPosition(bowlerAnim);
					p.x = com.x;
					p.z = com.z;
				}
				if (!bowlerFilterInit)
				{
					bowlerFiltered = p;
					bowlerVel = Vector3.zero;
					bowlerFilterInit = true;
				}
				bowlerFiltered = Vector3.SmoothDamp(bowlerFiltered, p, ref bowlerVel, 0.05f, Mathf.Infinity, dt);
			}

			if (trackedBall == null && session.Controller != null)
			{
				trackedBall = session.Controller.GetCurrentBallInstance();
				ballVelInit = false;
			}
			if (trackedBall != null && trackedBall.activeInHierarchy)
			{
				Vector3 bp = trackedBall.transform.position;
				if (!ballVelInit)
				{
					lastBallPos = bp;
					ballVelocity = Vector3.zero;
					ballVelInit = true;
				}
				Vector3 v = (bp - lastBallPos) / dt;
				ballVelocity = Vector3.Lerp(ballVelocity, v, 1f - Mathf.Exp(-12f * dt));
				lastBallPos = bp;
			}
		}

		private bool HasBall => trackedBall != null && trackedBall.activeInHierarchy && ballVelInit;

		// =====================================================================
		// Shots
		// =====================================================================

		private struct Pose
		{
			public Vector3 Position;
			public Vector3 Look;
			public float Fov;
			public float PosSmooth;
			public float LookSmooth;
			public float Sway;
		}

		private void UpdateRig(float dt)
		{
			PitchGeometry p = session.Pitch;
			if (p == null || dt <= 0f) return;

			bool cut;
			Pose pose = Current == CameraView.Auto ? AutoDirector(p, out cut) : ViewPose(Current, p, out cut);

			bool blending = Time.time < blendUntil;
			float posSmooth = blending ? Mathf.Max(pose.PosSmooth, 0.45f) : pose.PosSmooth;
			float lookSmooth = blending ? Mathf.Max(pose.LookSmooth, 0.3f) : pose.LookSmooth;

			if (cut)
			{
				rigPos = pose.Position;
				rigLook = pose.Look;
				rigFov = pose.Fov;
				rigPosVel = rigLookVel = Vector3.zero;
				rigFovVel = 0f;
			}
			else
			{
				rigPos = Vector3.SmoothDamp(rigPos, pose.Position, ref rigPosVel, posSmooth, Mathf.Infinity, dt);
				rigLook = Vector3.SmoothDamp(rigLook, pose.Look, ref rigLookVel, lookSmooth, Mathf.Infinity, dt);
				rigFov = Mathf.SmoothDamp(rigFov, pose.Fov, ref rigFovVel, fovSmoothTime, Mathf.Infinity, dt);
			}

			Vector3 dir = rigLook - rigPos;
			if (dir.sqrMagnitude < 0.0001f) dir = p.Forward;
			Quaternion rot = Quaternion.LookRotation(dir.normalized, Vector3.up);

			// Subtle handheld sway; long lenses get proportionally less so telephoto shots stay steady
			if (pose.Sway > 0f && swayAmount > 0f)
			{
				float t = Time.time * swayFrequency;
				float lensScale = Mathf.Clamp01(rigFov / 45f);
				float amp = swayAmount * pose.Sway * lensScale;
				float pitch = (Mathf.PerlinNoise(t, 0.37f) - 0.5f) * 2f * amp;
				float yaw = (Mathf.PerlinNoise(0.71f, t) - 0.5f) * 2f * amp;
				float roll = (Mathf.PerlinNoise(t * 0.7f, 5.3f) - 0.5f) * amp * 0.6f;
				rot *= Quaternion.Euler(pitch, yaw, roll);
			}

			directorTransform.SetPositionAndRotation(rigPos, rot);
			directorCam.fieldOfView = PortraitFov(rigFov);
		}

		/// <summary>The phone is held upright. Tests that render without a window set <see cref="ForceTall"/> or <see cref="ForceWide"/>.</summary>
		public static bool Tall => ForceTall || (!ForceWide && Screen.height > Screen.width);
		public static bool ForceTall, ForceWide;

		/// <summary>The lenses were chosen for a wide screen; open them up when the screen is tall.</summary>
		public static float PortraitFov(float landscapeFov)
		{
			if (!Tall) return landscapeFov;
			return 2f * Mathf.Rad2Deg * Mathf.Atan(Mathf.Tan(landscapeFov * 0.5f * Mathf.Deg2Rad) * 1.55f);
		}

		/// <summary>TV-style automatic director.</summary>
		private Pose AutoDirector(PitchGeometry p, out bool cut)
		{
			Shot next;
			string state = session.State;
			if (wicketThisBall && Time.time - wicketTime > 0.35f)
			{
				next = Shot.WicketCloseUp;
			}
			else if (state == "Bowling" && (reachedCrease || HasBall))
			{
				next = Shot.BehindArm;
			}
			else if (state == "Bowling")
			{
				next = Shot.RunUp;
			}
			else
			{
				next = Shot.Mark;
			}

			// Broadcast language: cut to the end-on and wicket shots, glide between the others
			cut = false;
			if (next != shot)
			{
				cut = next == Shot.BehindArm || next == Shot.WicketCloseUp;
				shot = next;
				shotStartTime = Time.time;
			}

			switch (shot)
			{
				case Shot.RunUp: return RunUpPose(p);
				case Shot.BehindArm: return BehindArmPose(p);
				case Shot.WicketCloseUp: return WicketPose(p);
				default: return MarkPose(p);
			}
		}

		private Pose ViewPose(CameraView view, PitchGeometry p, out bool cut)
		{
			cut = false;
			switch (view)
			{
				case CameraView.Batsman: return BatsmanPose(p);
				case CameraView.WicketKeeper: return KeeperPose(p);
				case CameraView.Broadcast: return BehindArmPose(p);
				case CameraView.SideOn: return SideOnPose(p);
				case CameraView.Stump: return StumpPose(p);
				default: return MarkPose(p);
			}
		}

		private Vector3 BowlerPoint(PitchGeometry p)
		{
			return bowlerFilterInit ? bowlerFiltered : p.BowlerEnd - p.Forward * (10f * p.Unit);
		}

		/// <summary>Ball position with a little velocity lead so the frame anticipates the delivery.</summary>
		private Vector3 BallLead(float lead)
		{
			return trackedBall.transform.position + ballVelocity * lead;
		}

		/// <summary>
		/// Blends the look point toward the ball, fading the tracking out as the ball nears the camera so
		/// the frame never whips down at the last moment.
		/// </summary>
		private Vector3 SoftBallLook(PitchGeometry p, Vector3 camPos, Vector3 baseLook, float maxWeight, float lead)
		{
			if (!HasBall) return baseLook;
			Vector3 ball = BallLead(lead);
			if (!BallBeforeStriker(p, ball)) return baseLook;
			float near = Mathf.Max(1.5f, 0.3f * p.Length);
			float dist = PitchGeometry.FlatDistance(ball, camPos);
			float w = maxWeight * Mathf.Clamp01((dist - near * 0.5f) / near);
			ball.y = Mathf.Lerp(baseLook.y, ball.y, 0.2f); // pan with the ball, barely tilt with its bounce
			return Vector3.Lerp(baseLook, ball, w);
		}

		private static bool BallBeforeStriker(PitchGeometry p, Vector3 ball)
		{
			float along = p.Along(ball);
			return along > -2f * p.Unit && along < p.Length + 1.5f * p.Unit;
		}

		// Bowler at his mark: low three-quarter angle with a slow cinematic push-in
		private Pose MarkPose(PitchGeometry p)
		{
			Vector3 b = BowlerPoint(p);
			b.y = p.GroundY;
			float push = Mathf.Clamp01((Time.time - shotStartTime) / 6f);
			float back = Mathf.Lerp(5.6f, 4.4f, push * push * (3f - 2f * push));
			return new Pose
			{
				Position = b - p.Forward * back + p.Right * (Tall ? 0.6f : 1.9f) + Vector3.up * 1.9f,
				Look = b + p.Forward * 3f + Vector3.up * 1.2f,
				Fov = markFov,
				PosSmooth = 0.6f,
				LookSmooth = 0.35f,
				Sway = 1f
			};
		}

		// Run-up: tracking dolly behind and to the side of the bowler, framing the stumps ahead
		private Pose RunUpPose(PitchGeometry p)
		{
			float u = p.Unit;
			Vector3 b = BowlerPoint(p);
			b.y = p.GroundY;
			float toCrease = Mathf.Clamp01(-p.Along(b) / Mathf.Max(6f, 18f * u)); // 1 = far back, 0 = at the crease
			// a tall screen is narrow: stay almost behind him and look less far ahead, or he is cut off at the edge
			bool tall = Tall;
			return new Pose
			{
				Position = b - p.Forward * ((tall ? 5.0f : 4.6f) + 1.6f * toCrease) + p.Right * (tall ? 0.35f : 1.4f) + Vector3.up * 2.1f,
				Look = Vector3.Lerp(b + Vector3.up * 1.3f, p.BatsmanEnd + Vector3.up * 0.6f, tall ? 0.09f : 0.3f),
				Fov = Mathf.Lerp(runUpFov - 6f, runUpFov, toCrease),
				PosSmooth = 0.08f,
				LookSmooth = 0.07f,
				Sway = 0.8f
			};
		}

		// Classic end-on TV shot from high behind the bowler's arm
		private Pose BehindArmPose(PitchGeometry p)
		{
			float u = p.Unit;
			Vector3 baseLook = p.BatsmanEnd - p.Forward * (4f * u) + Vector3.up * (0.6f * u);
			Vector3 look = baseLook;
			float fov = behindArmFov;
			if (HasBall)
			{
				Vector3 ball = BallLead(0.06f);
				if (BallBeforeStriker(p, ball))
				{
					ball.y = Mathf.Lerp(baseLook.y, ball.y, 0.15f);
					look = Vector3.Lerp(baseLook, ball, 0.45f);
					// Gentle zoom as the ball travels down the pitch
					float t = Mathf.Clamp01(p.Along(ball) / p.Length);
					fov = Mathf.Lerp(behindArmFov, behindArmFov * 0.82f, t);
				}
			}
			return new Pose
			{
				// Long telephoto from high behind the bowler's arm: the compressed, end-on TV picture
				Position = p.BowlerEnd - p.Forward * (24f * u) + Vector3.up * (5.6f * u) + p.Right * (0.55f * u),
				Look = look,
				Fov = fov,
				PosSmooth = 0.5f,
				LookSmooth = 0.28f,
				Sway = 0.6f
			};
		}

		// Wicket: low side-on close-up of the shattered stumps with a slow push
		private Pose WicketPose(PitchGeometry p)
		{
			float u = p.Unit;
			float push = Mathf.Clamp01((Time.time - shotStartTime) / 2.5f);
			return new Pose
			{
				Position = p.BatsmanEnd + p.Right * (4.5f * u) - p.Forward * (2.2f * u) + Vector3.up * (0.75f * u),
				Look = p.BatsmanEnd + Vector3.up * (0.45f * u),
				Fov = Mathf.Lerp(wicketFov + 6f, wicketFov, push * push * (3f - 2f * push)),
				PosSmooth = 0.8f,
				LookSmooth = 0.3f,
				Sway = 1f
			};
		}

		// Batting camera (as in modern cricket games): just behind and above the striker's stumps, looking
		// straight down the pitch on a ~30 degree lens. The far stumps sit on the centre line, the whole
		// run-up is in frame, and the ball grows toward the camera so line, length, swing and bounce read
		// clearly. The frame stays locked on the pitch (no chasing the ball) - exactly what a batsman sees.
		private Pose BatsmanPose(PitchGeometry p)
		{
			float u = p.Unit;
			Vector3 pos = p.BatsmanEnd + p.Forward * (3.1f * u) + Vector3.up * (2.05f * u);
			Vector3 look = p.BowlerEnd - p.Forward * (1.5f * u) + Vector3.up * (1.05f * u);
			// Lift the frame a touch while the bowler runs in so his whole body is visible
			if (!reachedCrease && !HasBall) look += Vector3.up * (0.25f * u);
			return new Pose
			{
				Position = pos,
				Look = look,
				Fov = batsmanFov,
				PosSmooth = 0.35f,
				LookSmooth = 0.35f,
				Sway = 0.15f
			};
		}

		/// <summary>
		/// Line-and-length (aiming) camera used while the player places the target: from behind the bowler's
		/// stumps at umpire height, a tight lens on the striker's half of the pitch.
		/// </summary>
		private void PosePitchCam(PitchGeometry p)
		{
			if (session == null || session.PitchState == null) return;
			Camera cam = session.PitchState.PitchCamera;
			if (cam == null || p == null || !p.IsValid) return;
			float u = p.Unit;
			Vector3 pos = p.BowlerEnd - p.Forward * (2.2f * u) + Vector3.up * (3.4f * u);
			Vector3 look = p.BatsmanEnd - p.Forward * (6.0f * u);
			cam.transform.SetPositionAndRotation(pos, Quaternion.LookRotation(look - pos, Vector3.up));
			cam.fieldOfView = PortraitFov(pitchCamFov);
			cam.nearClipPlane = 0.05f;
		}

		// Wicket-keeper's view: crouched behind the striker's stumps, just outside a right-hander's off stump.
		// The stumps sit in the lower part of the frame with the bowler running in down the middle.
		// Like a real keeper it stands back for pace and comes up to the stumps for spin.
		private Pose KeeperPose(PitchGeometry p)
		{
			bool spin = session != null && session.CurrentInfo.Category == BowlerCategory.Spin;
			float back = spin ? 1.7f : 3.4f;     // metres behind the stumps (characters are full size)
			float height = spin ? 1.15f : 1.35f; // crouched eye line
			Vector3 pos = p.BatsmanEnd + p.Forward * back - p.Right * 0.3f + Vector3.up * height;

			// Aim low and down the pitch so the full stumps stay in shot under the bowler
			Vector3 baseLook = p.BatsmanEnd - p.Forward * (back * 1.9f) + Vector3.up * 0.45f;
			Vector3 look = baseLook;
			if (!reachedCrease && !HasBall)
				look = Vector3.Lerp(baseLook, BowlerPoint(p) + Vector3.up * 1.0f, 0.15f);
			look = SoftBallLook(p, pos, look, 0.35f, 0.04f);
			return new Pose
			{
				Position = pos,
				Look = look,
				Fov = spin ? keeperFov + 4f : keeperFov,
				PosSmooth = 0.3f,
				LookSmooth = 0.18f,
				Sway = 0.5f
			};
		}

		// Square of the wicket: pans and gently dollies with the action
		private Pose SideOnPose(PitchGeometry p)
		{
			float u = p.Unit;
			Vector3 subject = HasBall ? BallLead(0.05f) : BowlerPoint(p) + Vector3.up * (1.2f * u);
			float along = Mathf.Clamp(p.Along(subject), -15f * u, p.Length + 2f * u);
			Vector3 dolly = p.BowlerEnd + p.Forward * Mathf.Lerp(p.Length * 0.5f, along, 0.35f);
			dolly.y = p.GroundY;
			return new Pose
			{
				Position = dolly + p.Right * (26f * u) + Vector3.up * (2.6f * u),
				Look = new Vector3(subject.x, p.GroundY + 1.0f, subject.z),
				Fov = sideOnFov,
				PosSmooth = 0.6f,
				LookSmooth =  0.24f,
				Sway = 0.7f
			};
		}

		private Pose StumpPose(PitchGeometry p)
		{
			float u = p.Unit;
			Vector3 baseLook = p.BowlerEnd + Vector3.up * (1.3f * u);
			Vector3 pos = p.BatsmanEnd - p.Forward * (0.18f * u) + Vector3.up * (0.45f * u);
			Vector3 look = SoftBallLook(p, pos, baseLook, 0.5f, 0.04f);
			return new Pose
			{
				Position = pos,
				Look = look,
				Fov = stumpFov,
				PosSmooth = 0.2f,
				LookSmooth = 0.12f,
				Sway = 0f
			};
		}
	}
}
