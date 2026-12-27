using System;
using System.Collections.Generic;
using UnityEngine;
using CricketGame.Core;
using CricketGame.GameplayStates;
using CricketBowlingAnimations;

namespace CricketGame.Gameplay
{
	public enum BowlerCategory { Pace, Spin }

	/// <summary>Display info about a bowler prefab/instance.</summary>
	public struct BowlerInfo
	{
		public string Name;
		public string Key;        // prefab name, e.g. "L Swing Bowler" (portrait cache key)
		public BowlerCategory Category;
		public bool LeftArm;
		public string Style;      // e.g. "Right-arm Fast"
		public string ShortType;  // "PACE" / "SPIN"
	}

	/// <summary>One completed delivery, used by the HUD and stats.</summary>
	public class DeliveryRecord
	{
		public int BallNumber;          // 1-based in the session
		public string OverBall;         // "2.3"
		public string BowlerName;
		public BowlerCategory Category;
		public DeliveryType Delivery;
		public BowlingLength Length;
		public float SpeedKmh;
		public bool OverTheWicket;
		public bool Wicket;
	}

	/// <summary>
	/// Central game-flow controller for the bowling prototype.
	/// - Owns keyboard input (so keys only work in the right game state)
	/// - Bowler change, bowling side (over/around the wicket) and delivery selection
	/// - Tracks overs, wickets and speeds for the HUD
	/// Works on top of the existing state machine (IntroCam -> PitchCam -> CameraFollow -> Bowling).
	/// </summary>
	[DefaultExecutionOrder(-50)]
	public class BowlingSession : MonoBehaviour
	{
		public const int BallsPerOver = 6;
		public const float KmhPerSpeedUnit = 10f; // matches SpeedController display (12 -> 120 km/h)

		public static BowlingSession Instance { get; private set; }

		// ---------- Events ----------
		public event Action SetupChanged;                   // bowler / side / delivery changed
		public event Action<DeliveryRecord> DeliveryCompleted;
		public event Action<int> OverCompleted;             // over number just completed
		public event Action WicketHit;
		public event Action<string, string> StateChanged;   // (previous, current)

		// ---------- References ----------
		public BowlingController Controller { get; private set; }
		public GameStateMachine StateMachine { get; private set; }
		public PitchCamState PitchState { get; private set; }
		public BowlerFollowCamera FollowCamera { get; private set; }
		public PitchGeometry Pitch { get; private set; }

		// ---------- Stats ----------
		public int BallsBowled { get; private set; }
		public int Wickets { get; private set; }
		public float TopSpeedKmh { get; private set; }
		public float AverageSpeedKmh => BallsBowled > 0 ? speedSum / BallsBowled : 0f;
		public DeliveryRecord LastDelivery { get; private set; }
		public readonly List<DeliveryRecord> CurrentOver = new List<DeliveryRecord>(BallsPerOver);
		public string OversText => $"{BallsBowled / BallsPerOver}.{BallsBowled % BallsPerOver}";

		/// <summary>Set by the HUD while a modal (bowler menu, pause) is open.</summary>
		public bool InputBlocked { get; set; }

		/// <summary>MatchManager runs the game: no aiming countdown and no keyboard shortcuts.</summary>
		public bool ExternalFlow { get; set; }

		private float speedSum;
		private bool bowlRequested;
		private DeliveryRecord pending;
		private float lastFinalizeTime = -10f;
		private string lastState = "";
		private readonly List<DeliveryType> deliveryBuffer = new List<DeliveryType>(8);

		public string State => StateMachine != null ? StateMachine.GetCurrentStateName() : "None";
		public GameObject CurrentBowler => Controller != null ? Controller.GetCurrentBowlerInstance() : null;

		private void Awake()
		{
			if (Instance != null && Instance != this)
			{
				Destroy(this);
				return;
			}
			Instance = this;
			GameplayInputGate.ManagedBySession = true;
			// Even frame pacing: an uncapped, un-synced frame rate presents frames at uneven intervals on a
			// 60/120/144 Hz screen, which reads as stutter in animation and camera motion.
			QualitySettings.vSyncCount = 1;
			Application.targetFrameRate = Application.isMobilePlatform ? 60 : -1; // phones default to 30
			ResolveReferences();
		}

		private void OnDestroy()
		{
			if (Instance == this)
			{
				Instance = null;
				GameplayInputGate.ManagedBySession = false;
				if (Time.timeScale == 0f) Time.timeScale = 1f;
			}
		}

		private void OnEnable()
		{
			BowlerEvents.OnBallReleased += HandleBallReleased;
			BowlerEvents.OnWicketBroken += HandleWicketBroken;
		}

		private void OnDisable()
		{
			BowlerEvents.OnBallReleased -= HandleBallReleased;
			BowlerEvents.OnWicketBroken -= HandleWicketBroken;
		}

		private void ResolveReferences()
		{
			if (Controller == null) Controller = FindAnyObjectByType<BowlingController>();
			if (StateMachine == null) StateMachine = FindAnyObjectByType<GameStateMachine>();
			if (PitchState == null) PitchState = FindAnyObjectByType<PitchCamState>(FindObjectsInactive.Include);
			if (FollowCamera == null) FollowCamera = FindAnyObjectByType<BowlerFollowCamera>(FindObjectsInactive.Include);
			if (Pitch == null || !Pitch.IsValid)
			{
				Pitch = PitchGeometry.Resolve(Controller);
			}
		}

		private void Update()
		{
			EnsureBowlerPolish();
			string state = State;
			if (state != lastState)
			{
				string prev = lastState;
				lastState = state;
				OnStateChanged(prev, state);
			}

			if (PitchState != null)
			{
				PitchState.PauseTimer = ExternalFlow || InputBlocked || Time.timeScale == 0f;
			}

			if (!InputBlocked && !ExternalFlow && Time.timeScale > 0f)
			{
				HandleKeys();
			}
		}

		private GameObject polishedBowler;

		/// <summary>Adds run-up foot locking and the ball-in-hand visual to whichever bowler is active.</summary>
		private void EnsureBowlerPolish()
		{
			GameObject bowler = CurrentBowler;
			if (bowler == polishedBowler || bowler == null) return;
			polishedBowler = bowler;
			var speedCtl = Controller != null ? Controller.SpeedControllerRef : null;
			if (speedCtl != null)
			{
				var profile = DeliveryPhysics.Get(DeliveryPhysics.CurrentStyle(DeliveryType.Flat));
				speedCtl.UseExternalMeter(profile.MinSpeed, profile.MaxSpeed);
			}
			Animator a = bowler.GetComponentInChildren<Animator>();
			if (a != null && a.GetComponent<BowlerAnimationPolish>() == null)
			{
				a.gameObject.AddComponent<BowlerAnimationPolish>();
			}
		}

		private void OnStateChanged(string previous, string current)
		{
			if (current != "Bowling")
			{
				bowlRequested = false;
			}
			if (previous == "Bowling" && current != "Bowling")
			{
				FinalizeDelivery();
			}
			StateChanged?.Invoke(previous, current);
		}

		private void HandleKeys()
		{
			if (Input.GetKeyDown(KeyCode.P) || Input.GetKeyDown(KeyCode.Space) || Input.GetKeyDown(KeyCode.Return))
			{
				if (!LockPace()) RequestBowl(); // PitchCam: first press locks the pace, next press bowls
			}
			if (Input.GetKeyDown(KeyCode.Tab))
			{
				ToggleSide();
			}
			if (Input.GetKeyDown(KeyCode.C))
			{
				CameraViewManager.Instance?.NextView();
			}
			for (int i = 0; i < 4; i++)
			{
				if (Input.GetKeyDown(KeyCode.Alpha1 + i) || Input.GetKeyDown(KeyCode.Keypad1 + i))
				{
					SelectDeliveryByIndex(i);
				}
			}
		}

		// =====================================================================
		// Permissions
		// =====================================================================

		/// <summary>Bowler / side can be changed between deliveries only.</summary>
		public bool CanChangeSetup
		{
			get
			{
				if (Controller == null || bowlRequested) return false;
				string s = State;
				if (s != "PitchCam" && s != "CameraFollow" && s != "Failed") return false;
				var tester = CurrentTester();
				return tester == null || !tester.IsBowling;
			}
		}

		public bool CanBowl => State == "CameraFollow" && !bowlRequested && StateMachine != null && !StateMachine.IsTransitioning();

		// =====================================================================
		// Actions
		// =====================================================================

		/// <summary>Locks the speed shown on the meter (PitchCam). Returns true if it did.</summary>
		public bool LockPace()
		{
			if (State != "PitchCam" || InputBlocked || Controller == null) return false;
			var speed = Controller.SpeedControllerRef;
			if (speed == null || speed.IsSpeedSelected) return false;
			speed.ConfirmSpeed();
			return true;
		}

		public bool RequestBowl()
		{
			if (!CanBowl) return false;

			AnimationTester tester = CurrentTester();
			bowlRequested = true;
			StateMachine.TransitionToState("Bowling");
			if (tester != null)
			{
				tester.TriggerBowling();
			}
			return true;
		}

		public void ToggleSide()
		{
			if (!CanChangeSetup) return;
			Controller.SwitchCurrentBowlerSpawnPosition();
			AfterBowlerMoved();
		}

		public void SetSide(bool useSpawn01)
		{
			if (!CanChangeSetup) return;
			var mapping = Controller.GetCurrentSpawnMapping();
			if (mapping == null || mapping.useSpawn01 == useSpawn01) return;
			Controller.SetBowlingSide(useSpawn01);
			AfterBowlerMoved();
		}

		private string bodyShown = "";

		public bool ChangeBowler(int index)
		{
			if (!CanChangeSetup) return false;
			if (index == Controller.GetSelectedBowlerIndex() && CurrentBowler != null && bodyShown == PlayerBody.Current) return true;
			bodyShown = PlayerBody.Current;
			bool ok = Controller.ChangeBowler(index);
			AfterBowlerMoved();
			return ok;
		}

		public void SetDelivery(DeliveryType type)
		{
			if (Controller == null || State == "Bowling") return;
			Controller.SetDeliveryType(type);
			SetupChanged?.Invoke();
		}

		public void SelectDeliveryByIndex(int index)
		{
			var options = GetDeliveryOptions();
			if (index >= 0 && index < options.Count)
			{
				SetDelivery(options[index]);
			}
		}

		public void ResetStats()
		{
			BallsBowled = 0;
			Wickets = 0;
			TopSpeedKmh = 0f;
			speedSum = 0f;
			LastDelivery = null;
			CurrentOver.Clear();
			SetupChanged?.Invoke();
		}

		private void AfterBowlerMoved()
		{
			GameObject bowler = CurrentBowler;
			if (FollowCamera != null && bowler != null)
			{
				FollowCamera.SetTarget(bowler.transform);
				if (FollowCamera.isActiveAndEnabled)
				{
					FollowCamera.ResumeFollowing();
				}
			}
			SetupChanged?.Invoke();
		}

		// =====================================================================
		// Queries
		// =====================================================================

		public AnimationTester CurrentTester()
		{
			GameObject bowler = CurrentBowler;
			return bowler != null ? bowler.GetComponentInChildren<AnimationTester>() : null;
		}

		public BowlerInfo CurrentInfo => Describe(CurrentBowler != null ? CurrentBowler : Controller?.selectedBowlerPrefab);

		public DeliveryType CurrentDelivery => Controller != null ? Controller.GetCurrentDeliveryType() : DeliveryType.Flat;

		/// <summary>Deliveries the current bowler can bowl (default first).</summary>
		public List<DeliveryType> GetDeliveryOptions()
		{
			deliveryBuffer.Clear();
			GameObject bowler = CurrentBowler;
			BowlerProfile profile = bowler != null ? bowler.GetComponent<BowlerProfile>() : null;
			if (profile != null)
			{
				deliveryBuffer.AddRange(profile.GetSelectableDeliveries());
			}
			if (deliveryBuffer.Count == 0)
			{
				deliveryBuffer.Add(DeliveryType.Flat);
			}
			if (deliveryBuffer.Count > 4)
			{
				deliveryBuffer.RemoveRange(4, deliveryBuffer.Count - 4);
			}
			return deliveryBuffer;
		}

		public bool IsOnSpawn01
		{
			get
			{
				var mapping = Controller != null ? Controller.GetCurrentSpawnMapping() : null;
				return mapping == null || mapping.useSpawn01;
			}
		}

		/// <summary>True if bowling from the given side means "over the wicket" for the current bowler.</summary>
		public bool IsOverTheWicket(bool useSpawn01)
		{
			if (Controller == null) return useSpawn01;
			return IsOverTheWicket(Controller.GetCurrentSpawnMapping(), useSpawn01, CurrentInfo.LeftArm);
		}

		public bool IsOverTheWicket(BowlerSpawnMapping mapping, bool useSpawn01, bool leftArm)
		{
			if (mapping == null || mapping.spawn01 == null || mapping.spawn02 == null || Pitch == null)
			{
				return useSpawn01;
			}
			Transform mine = useSpawn01 ? mapping.spawn01 : mapping.spawn02;
			Transform other = useSpawn01 ? mapping.spawn02 : mapping.spawn01;
			// Bowler's left of the stumps (facing the batsman) = smaller lateral offset of the pair
			bool leftOfStumps = Pitch.Lateral(mine.position) < Pitch.Lateral(other.position);
			// Right-armer bowling from the left of the stumps is "over the wicket"; mirrored for left-armers
			return leftArm ? !leftOfStumps : leftOfStumps;
		}

		public string CurrentSideLabel => IsOverTheWicket(IsOnSpawn01) ? "OVER THE WICKET" : "AROUND THE WICKET";

		public static BowlerInfo Describe(GameObject bowler)
		{
			var info = new BowlerInfo { Name = "-", Category = BowlerCategory.Pace, Style = "", ShortType = "PACE" };
			if (bowler == null) return info;

			info.Key = bowler.name.Replace("(Clone)", "").Trim();
			info.Name = BowlerRoster.DisplayName(info.Key);
			AnimationTester tester = bowler.GetComponentInChildren<AnimationTester>(true);
			if (tester != null)
			{
				switch (tester.Animation)
				{
					case AnimationTester.BowlingAnimation.LeftArmFastBowler:
						info.LeftArm = true; info.Category = BowlerCategory.Pace; info.Style = "Left-arm Fast"; break;
					case AnimationTester.BowlingAnimation.LeftArmMediumFastBowler:
						info.LeftArm = true; info.Category = BowlerCategory.Pace; info.Style = "Left-arm Fast-Medium"; break;
					case AnimationTester.BowlingAnimation.LeftArmOrthodoxSpinner:
						info.LeftArm = true; info.Category = BowlerCategory.Spin; info.Style = "Left-arm Orthodox"; break;
					case AnimationTester.BowlingAnimation.LeftArmWristSpinner:
						info.LeftArm = true; info.Category = BowlerCategory.Spin; info.Style = "Left-arm Wrist Spin"; break;
					case AnimationTester.BowlingAnimation.RightArmFastBowler:
						info.LeftArm = false; info.Category = BowlerCategory.Pace; info.Style = "Right-arm Fast"; break;
					case AnimationTester.BowlingAnimation.RightArmMediumFastBowler:
						info.LeftArm = false; info.Category = BowlerCategory.Pace; info.Style = "Right-arm Fast-Medium"; break;
					case AnimationTester.BowlingAnimation.RightArmLegSpinner:
						info.LeftArm = false; info.Category = BowlerCategory.Spin; info.Style = "Right-arm Leg Spin"; break;
					case AnimationTester.BowlingAnimation.RightArmOffSpinner:
						info.LeftArm = false; info.Category = BowlerCategory.Spin; info.Style = "Right-arm Off Spin"; break;
				}
			}
			else if (bowler.CompareTag("Spin Bowler"))
			{
				info.Category = BowlerCategory.Spin;
				info.Style = "Spinner";
			}
			else
			{
				info.Style = "Pace Bowler";
			}
			info.ShortType = info.Category == BowlerCategory.Spin ? "SPIN" : "PACE";
			return info;
		}

		public static string DeliveryName(DeliveryType type)
		{
			switch (type)
			{
				case DeliveryType.Flat: return "STRAIGHT";
				case DeliveryType.SeamIn: return "SEAM IN";
				case DeliveryType.SeamOut: return "SEAM OUT";
				case DeliveryType.Inswing: return "INSWING";
				case DeliveryType.Outswing: return "OUTSWING";
				case DeliveryType.LegSpin: return "LEG SPIN";
				case DeliveryType.OffSpin: return "OFF SPIN";
				default: return type.ToString().ToUpperInvariant();
			}
		}

		public static string LengthName(BowlingLength length)
		{
			switch (length)
			{
				case BowlingLength.Yorker: return "YORKER";
				case BowlingLength.FullLength: return "FULL";
				case BowlingLength.GoodLength: return "GOOD LENGTH";
				case BowlingLength.ShortLength: return "SHORT";
				case BowlingLength.Bouncer: return "BOUNCER";
				default: return length.ToString().ToUpperInvariant();
			}
		}

		// =====================================================================
		// Delivery tracking
		// =====================================================================

		private void HandleBallReleased(GameObject ball)
		{
			if (Controller == null) return;
			var info = CurrentInfo;
			var speed = Controller.SpeedControllerRef;
			pending = new DeliveryRecord
			{
				BowlerName = info.Name,
				Category = info.Category,
				Delivery = Controller.GetCurrentDeliveryType(),
				Length = Controller.GetCurrentBowlingLength(),
				SpeedKmh = Mathf.Round((speed != null ? speed.GetPreciseSpeed() : 12f) * KmhPerSpeedUnit),
				OverTheWicket = IsOverTheWicket(IsOnSpawn01),
				Wicket = false
			};
		}

		private void HandleWicketBroken(WicketBreakingSystem wicket)
		{
			if (pending != null)
			{
				if (!pending.Wicket)
				{
					pending.Wicket = true;
					WicketHit?.Invoke();
				}
			}
			else if (LastDelivery != null && !LastDelivery.Wicket && Time.time - lastFinalizeTime < 3f)
			{
				// Ball hit the stumps just after the state flipped back to the pitch camera
				LastDelivery.Wicket = true;
				Wickets++;
				WicketHit?.Invoke();
				DeliveryCompleted?.Invoke(LastDelivery);
			}
		}

		private void FinalizeDelivery()
		{
			if (pending == null) return;

			if (CurrentOver.Count >= BallsPerOver)
			{
				CurrentOver.Clear();
			}

			BallsBowled++;
			pending.BallNumber = BallsBowled;
			int ballInOver = (BallsBowled - 1) % BallsPerOver + 1;
			pending.OverBall = $"{(BallsBowled - 1) / BallsPerOver}.{ballInOver}";
			speedSum += pending.SpeedKmh;
			TopSpeedKmh = Mathf.Max(TopSpeedKmh, pending.SpeedKmh);
			if (pending.Wicket) Wickets++;

			CurrentOver.Add(pending);
			LastDelivery = pending;
			pending = null;
			lastFinalizeTime = Time.time;

			DeliveryCompleted?.Invoke(LastDelivery);
			if (BallsBowled % BallsPerOver == 0)
			{
				OverCompleted?.Invoke(BallsBowled / BallsPerOver);
			}
		}
	}
}
