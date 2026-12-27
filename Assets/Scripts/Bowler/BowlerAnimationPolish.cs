using UnityEngine;
using CricketBowlingAnimations;

namespace CricketGame.Gameplay
{
	/// <summary>
	/// Runtime polish for the bowler. BowlingSession adds it to the active bowler.
	///
	/// 1) Smooth run-up. The bowling clips have per-frame leg keys but a heavily keyframe-reduced root
	///    curve (about 40 keys for 7.5 s), so the body surges between 3 and 14 m/s out of step with the
	///    legs. During the run-up the root velocity is low-pass filtered; whatever distance the filter
	///    holds back is paid back gently, and in full before the delivery stride, so the bowler still
	///    reaches the crease exactly where the clip puts him.
	///
	/// 2) Planted feet. Smoothing the body alone would leave the stance foot skating, so each foot that
	///    touches down is pinned to its contact point with humanoid foot IK until it lifts off. The knee
	///    absorbs the difference, as a real runner's does.
	///
	/// 3) Ball in hand. A visual copy of the match ball sits in the bowling hand from the mark until the
	///    release event, so the real ball no longer pops into existence at release. The real ball is
	///    released from the same point (see PlayerAnimationController.GetCurrentAnimatedSpawnPosition).
	/// </summary>
	[DefaultExecutionOrder(-100)]
	[DisallowMultipleComponent]
	public class BowlerAnimationPolish : MonoBehaviour
	{
		[Header("Run-up smoothing")]
		public bool smoothRunUp = true;
		[Tooltip("Time constant of the root-velocity filter (s). Higher = smoother body, more lag.")]
		public float rootSmoothTime = 0.22f;
		[Tooltip("Time constant for paying back the distance the filter held back (s).")]
		public float catchUpTime = 0.45f;
		[Tooltip("Smoothing and planting stop this many seconds before release (delivery stride stays as authored).")]
		public float releaseLead = 0.08f;

		[Header("Foot planting (IK)")]
		public bool plantFeet = true;
		[Tooltip("An ankle lower than this above the ground can plant (m, scaled by the bowler).")]
		public float plantHeight = 0.21f;
		[Tooltip("An ankle moving slower than this can plant (m/s, scaled).")]
		public float plantSpeed = 5f;
		[Tooltip("The plant ends when the ankle rises this much above its contact height (m, scaled).")]
		public float liftRise = 0.05f;
		[Tooltip("The plant ends if the animated foot wanders this far from the pinned point (m, scaled).")]
		public float maxStretch = 0.3f;
		public float blendInTime = 0.04f;
		public float blendOutTime = 0.09f;

		[Header("Ball in hand")]
		public bool showBallInHand = true;

		public bool LeftArm { get; private set; }
		public bool HasHand => hand != null;
		public BowlerAction Action { get; private set; }
		private RuntimeAnimatorController ownController;

		/// <summary>Gives this bowler his own action (null = the one of the prefab). Only between balls.</summary>
		public void UseAction(BowlerAction action)
		{
			if (anim == null || Action == action) return;
			if (ownController == null) ownController = anim.runtimeAnimatorController;
			Action = action;
			anim.runtimeAnimatorController = action != null ? action.controller : ownController;
			releaseClip = null;
			smoothRunUp = action == null; // the new clips have a clean root curve
			ToMark();
		}

		/// <summary>
		/// Stands the bowler where his run-up must start for the ball to leave the hand just past the popping crease.
		/// Keeps the side of the wicket the session put him on.
		/// </summary>
		public void ToMark()
		{
			var g = BowlingSession.Instance != null ? BowlingSession.Instance.Pitch : null;
			if (Action == null || g == null || !g.IsValid) return;
			float scale = transform.lossyScale.y * (Action.humanScale > 0.01f ? anim.humanScale / Action.humanScale : 1f);
			Vector3 p = g.BowlerEnd + g.Forward * (1.35f * g.Unit - Action.releaseAlong * scale) + g.Right * g.Lateral(transform.position);
			p.y = transform.position.y;
			transform.SetPositionAndRotation(p, Quaternion.LookRotation(g.Forward, Vector3.up));
		}
		/// <summary>World position of the ball held in the bowling hand.</summary>
		public Vector3 BallWorldPosition => heldBall != null ? heldBall.transform.position : HandBallPoint();

		private struct Foot
		{
			public bool planted, havePrev;
			public Vector3 lockPos, prev;
			public float lockHeight, weight;
		}

		private Animator anim;
		private Transform hips, hand, handFinger;
		private Vector3 smoothVel, debt;
		private bool window;           // run-up phase: smoothing + planting active
		private bool inBowling, toBowling;
		private Foot left, right;
		private float releaseTime = -1f;
		private AnimationClip releaseClip;
		private GameObject heldBall;
		private bool released;

		/// <summary>
		/// Ground-plane position the cameras should follow: the hips (final, after root smoothing and IK)
		/// for a polished bowler, else the Animator's body position.
		/// </summary>
		public static Vector3 BodyPosition(Animator a)
		{
			var polish = a.GetComponent<BowlerAnimationPolish>();
			if (polish != null && polish.hips != null) return polish.hips.position;
			return a.bodyPosition;
		}

		private void Awake()
		{
			anim = GetComponent<Animator>();
			if (anim != null) anim.cullingMode = AnimatorCullingMode.AlwaysAnimate; // the ball leaves from his hand even if no camera is on him
			var tester = GetComponentInChildren<AnimationTester>(true);
			LeftArm = tester != null && tester.Animation.ToString().StartsWith("LeftArm");
			if (anim != null && anim.isHuman)
			{
				hips = anim.GetBoneTransform(HumanBodyBones.Hips);
				hand = anim.GetBoneTransform(LeftArm ? HumanBodyBones.LeftHand : HumanBodyBones.RightHand);
				handFinger = anim.GetBoneTransform(LeftArm ? HumanBodyBones.LeftMiddleProximal : HumanBodyBones.RightMiddleProximal);
			}
		}

		private void OnDisable()
		{
			if (heldBall != null) heldBall.SetActive(false);
		}

		private void OnDestroy()
		{
			if (heldBall != null) Destroy(heldBall);
		}

		// ---------------------------------------------------------------- animation event
		/// <summary>Animation event on the bowling clip (also handled by PlayerAnimationController).</summary>
		public void OnBallReleased()
		{
			released = true;
			if (heldBall != null) heldBall.SetActive(false);
		}

		// ---------------------------------------------------------------- root motion
		private void OnAnimatorMove()
		{
			if (anim == null) return;
			Vector3 before = transform.position;
			anim.ApplyBuiltinRootMotion();
			if (!anim.applyRootMotion) return;

			float dt = Time.deltaTime;
			var st = anim.GetCurrentAnimatorStateInfo(0);
			inBowling = st.IsName("Bowling");
			toBowling = anim.IsInTransition(0) && anim.GetNextAnimatorStateInfo(0).IsName("Bowling");
			float clipTime = inBowling ? st.normalizedTime * st.length : 0f;
			float rel = inBowling ? ReleaseTime() : -1f;
			window = (inBowling || toBowling) && (rel <= 0f || clipTime < rel - releaseLead);

			if (!inBowling && !toBowling)
			{
				smoothVel = Vector3.zero;
				debt = Vector3.zero;
				return;
			}
			if (Action != null && inBowling && dt > 0f && clipTime > 0.4f && clipTime < Action.releaseTime) HitTheMark(clipTime, dt);
			if (!smoothRunUp || dt <= 0f) return;

			Vector3 moved = transform.position - before;
			Vector3 flat = new Vector3(moved.x, 0f, moved.z);
			// Run-up: strong filter. Release and follow-through: light filter with a faster pay-back,
			// so the authored action reads crisply but without single-frame velocity jumps.
			float tau = window ? rootSmoothTime : 0.08f;
			float payback = window ? catchUpTime : 0.25f;
			Vector3 vRaw = flat / dt;
			smoothVel += (vRaw - smoothVel) * (1f - Mathf.Exp(-dt / tau));
			Vector3 s = smoothVel * dt;
			debt += flat - s;
			Vector3 back = debt * (1f - Mathf.Exp(-dt / payback));
			debt -= back;
			Vector3 step = s + back;
			transform.position = before + step + Vector3.up * moved.y;
		}

		/// <summary>
		/// Lengthens or shortens the strides a little, so that every bowler lets go at the same place past the crease
		/// whatever the blend into the run-up cost him.
		/// </summary>
		private void HitTheMark(float clipTime, float dt)
		{
			var g = BowlingSession.Instance != null ? BowlingSession.Instance.Pitch : null;
			if (g == null || !g.IsValid || hips == null || Action.travel == null || Action.travel.length < 2) return;
			float scale = transform.lossyScale.y * (Action.humanScale > 0.01f ? anim.humanScale / Action.humanScale : 1f);
			float hand = g.Along(hips.position) + (Action.releaseAlong - Action.travel.Evaluate(clipTime)) * scale;
			float off = 1.35f * g.Unit - hand;
			float left = Mathf.Max(0.15f, Action.releaseTime - clipTime);
			transform.position += g.Forward * (Mathf.Clamp(off / left, -0.7f, 0.7f) * dt);
		}

		// ---------------------------------------------------------------- foot IK
		private void OnAnimatorIK(int layerIndex)
		{
			if (anim == null || !plantFeet) return;
			float dt = Time.deltaTime;
			if (dt <= 0f) return;
			float scale = transform.lossyScale.y;
			PlantFoot(AvatarIKGoal.LeftFoot, ref left, dt, scale);
			PlantFoot(AvatarIKGoal.RightFoot, ref right, dt, scale);
		}

		private void PlantFoot(AvatarIKGoal goal, ref Foot f, float dt, float scale)
		{
			Vector3 animPos = anim.GetIKPosition(goal); // this frame's animated foot (goals reset each frame)
			float h = animPos.y - transform.position.y;
			float v = f.havePrev ? Flat(animPos - f.prev).magnitude / dt : 99f;
			f.prev = animPos;
			f.havePrev = true;

			if (!window)
			{
				f.planted = false;
			}
			else if (!f.planted)
			{
				if (h < plantHeight * scale && v < plantSpeed * scale)
				{
					f.planted = true;
					f.lockPos = animPos;
					f.lockHeight = h;
				}
			}
			else if (h > f.lockHeight + liftRise * scale || Flat(animPos - f.lockPos).magnitude > maxStretch * scale)
			{
				f.planted = false;
			}

			float rate = dt / Mathf.Max(0.001f, f.planted ? blendInTime : blendOutTime);
			f.weight = Mathf.MoveTowards(f.weight, f.planted ? 1f : 0f, rate);
			if (f.weight > 0f)
			{
				anim.SetIKPosition(goal, new Vector3(f.lockPos.x, animPos.y, f.lockPos.z));
				anim.SetIKPositionWeight(goal, f.weight);
			}
			else
			{
				anim.SetIKPositionWeight(goal, 0f);
			}
		}

		// ---------------------------------------------------------------- per frame
		private void LateUpdate()
		{
			if (anim == null) return;
			if (!inBowling && !toBowling)
			{
				// Back at the mark: a fresh ball once the last delivery is over
				var session = BowlingSession.Instance;
				if (session == null || session.State != "Bowling") released = false;
				left = default; right = default;
				ToMark();
				UpdateHeldBall(!released);
				return;
			}
			var st = anim.GetCurrentAnimatorStateInfo(0);
			if (inBowling && st.normalizedTime < 0.02f) released = false;
			UpdateHeldBall(!released);
		}

		private float ReleaseTime()
		{
			var infos = anim.GetCurrentAnimatorClipInfo(0);
			AnimationClip clip = null; float w = 0f;
			foreach (var ci in infos) if (ci.weight > w) { w = ci.weight; clip = ci.clip; }
			if (clip == null) return -1f;
			if (clip != releaseClip)
			{
				releaseClip = clip;
				releaseTime = -1f;
				foreach (var e in clip.events)
					if (e.functionName == "OnBallReleased") { releaseTime = e.time; break; }
			}
			return releaseTime;
		}

		/// <summary>Seconds until the ball leaves the hand, or -1 when he is not bowling or has let it go.</summary>
		public float ReleaseIn
		{
			get
			{
				if (anim == null || !inBowling || released) return -1f;
				float at = ReleaseTime();
				if (at < 0f) return -1f;
				var st = anim.GetCurrentAnimatorStateInfo(0);
				float left = at - st.normalizedTime * st.length;
				return left > 0f ? left / Mathf.Max(0.05f, anim.speed * st.speed) : -1f;
			}
		}

		private static Vector3 Flat(Vector3 v) { v.y = 0f; return v; }

		// ---------------------------------------------------------------- ball in hand
		private Vector3 HandBallPoint()
		{
			if (hand == null) return transform.position;
			if (handFinger == null) return hand.position;
			return Vector3.Lerp(hand.position, handFinger.position, 0.75f);
		}

		private void UpdateHeldBall(bool visible)
		{
			if (!showBallInHand || hand == null) return;
			if (visible && heldBall == null) heldBall = CreateBallVisual();
			if (heldBall == null) return;
			if (heldBall.activeSelf != visible) { heldBall.SetActive(visible); if (visible) CricketGame.Batting.GearLook.Ball(heldBall); }
			if (visible)
			{
				heldBall.transform.position = HandBallPoint();
				heldBall.transform.rotation = hand.rotation;
			}
		}

		private GameObject CreateBallVisual()
		{
			var controller = FindAnyObjectByType<BowlingController>();
			GameObject prefab = controller != null ? controller.BallPrefab : null;
			if (prefab == null) return null;

			// Instantiate under an inactive holder so none of the ball's gameplay scripts wake up.
			var holder = new GameObject("HeldBallHolder");
			holder.SetActive(false);
			GameObject copy = Instantiate(prefab, holder.transform);
			Vector3 worldScale = prefab.transform.lossyScale;
			foreach (var mb in copy.GetComponentsInChildren<MonoBehaviour>(true)) DestroyImmediate(mb);
			foreach (var j in copy.GetComponentsInChildren<Joint>(true)) DestroyImmediate(j);
			foreach (var rb in copy.GetComponentsInChildren<Rigidbody>(true)) DestroyImmediate(rb);
			foreach (var c in copy.GetComponentsInChildren<Collider>(true)) DestroyImmediate(c);
			foreach (var tr in copy.GetComponentsInChildren<TrailRenderer>(true)) DestroyImmediate(tr);
			foreach (var ps in copy.GetComponentsInChildren<ParticleSystem>(true)) DestroyImmediate(ps.gameObject);
			copy.name = "Ball (in hand)";
			copy.tag = "Untagged";
			copy.transform.SetParent(null, false);
			copy.transform.localScale = worldScale;
			Destroy(holder);
			copy.SetActive(true);
			CricketGame.Batting.GearLook.Ball(copy);
			return copy;
		}
	}
}
