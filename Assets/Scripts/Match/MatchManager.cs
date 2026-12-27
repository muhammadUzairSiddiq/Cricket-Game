using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using CricketGame.Audio;
using CricketGame.Batting;
using CricketGame.Gameplay;
using CricketGame.GameplayStates;
using CricketGame.Meta;

namespace CricketGame.Match
{
	public class BatterScore { public string Name, Body; public PlayerCard Card; public int Runs, Balls; public bool LeftHanded; }

	/// <summary>
	/// Runs a game from the first ball to the rewards screen, for every mode. The existing bowling system still
	/// bowls the ball; this class chooses or accepts the delivery, resolves the shot, fields it and keeps score.
	/// </summary>
	public class MatchManager : MonoBehaviour
	{
		public enum Phase { Menu, Intro, Aim, RunUp, Live, Dead, Break, Result }

		public static MatchManager Instance { get; private set; }

		// ---------- read by the HUD ----------
		public Phase Now { get; private set; } = Phase.Menu;
		public MatchConfig Config { get; private set; }
		public InningsState Innings { get; private set; }
		public InningsState First { get; private set; }
		public MatchResult Result { get; private set; }
		public Teams.Team Opponent { get; private set; }
		public BatterScore Striker { get; private set; }
		public BatterScore NonStriker { get; private set; }
		public PlayerCard Bowler { get; private set; }
		public string BowlerName { get; private set; } = "";
		public float LastKmh { get; private set; }
		public bool FreeHit { get; private set; }
		public int CleanHits { get; private set; }
		public int Combo { get; private set; }
		public float LongestHit { get; private set; }
		/// <summary>Aiming help for barrier tasks: 1 = hit here, -1 = blocked, 0 = does not count. Angle: 0 straight, + screen right.</summary>
		public int BarrierAt(float angle) { return barriers != null ? barriers.StateAt(angle) : 0; }
		public string BarrierHint => barriers != null && Config != null && Config.Kind == MatchKind.Barrier ? barriers.Hint : "";
		public bool PlayerBatting => Innings != null && Innings.PlayerBatting;
		public bool Paused { get; private set; }
		public float PerfectFrom { get; private set; } = 0.72f;
		public float PerfectTo { get; private set; } = 0.86f;
		public const float NoBallFrom = 0.945f;

		public event Action PhaseChanged;
		public event Action ScoreChanged;
		/// <summary>(big text, small text, colour)</summary>
		public event Action<string, string, Color> Popup;
		/// <summary>Timing feedback: grade and signed error in ms.</summary>
		public event Action<Grade, float> Timing;

		/// <summary>Plays by itself; used to test the game without a person.</summary>
		public static bool Bot;

		private BowlingSession session;
		private MatchCamera cam;
		private FieldingTeam field;
		private BarrierField barriers;
		private BatsmanRig batter;
		private Crew crew;
		private Replay replay;
		private Ground ground;
		private TargetDragger dragger;
		private WicketBreakingSystem wicket;
		private readonly BattingInput input = new BattingInput();
		private System.Random rng = new System.Random();

		private GameObject liveBall, hitBall, pitchMark;
		private bool released, wicketBroken, finishBall, playerBowlTapped, quit, simulateOver;
		private float liveScale = 1f;
		private readonly Dictionary<string, int> ballsBowled = new Dictionary<string, int>();
		private string lastOverBowler = "";
		private string lastDeliveryKey = "";
		private int repeats, nextBatter;
		private readonly List<BatterScore> order = new List<BatterScore>();

		private static readonly Color Gold = new Color(1f, 0.79f, 0.2f), Green = new Color(0.25f, 0.9f, 0.45f), Red = new Color(1f, 0.35f, 0.33f), White = Color.white;
		private static readonly string[] OppNames = { "A. Stone", "R. Vale", "K. Marsh", "D. Frost", "S. Hale", "J. Cross", "M. Reeve", "T. Boone", "L. Drake", "P. Nash", "C. Wolfe" };

		// =====================================================================
		// Setup
		// =====================================================================
		private void Awake() { Instance = this; }

		private void OnEnable() { BowlerEvents.OnBallReleased += OnReleased; BowlerEvents.OnWicketBroken += OnBroken; }
		private void OnDisable() { BowlerEvents.OnBallReleased -= OnReleased; BowlerEvents.OnWicketBroken -= OnBroken; }

		private void OnDestroy()
		{
			if (Instance == this) Instance = null;
			BowlingState.ExternalFinish = null;
			CameraViewManager.HideTarget = false;
			DeliveryPhysics.MovementFactor = 1f;
			Time.timeScale = 1f;
			Time.fixedDeltaTime = 0.02f;
		}

		private void OnReleased(GameObject b)
		{
			liveBall = b; released = true;
		}

		private void OnBroken(WicketBreakingSystem w) { wicketBroken = true; GameAudio.Stumps(); }

		private IEnumerator Start()
		{
			session = BowlingSession.Instance;
			session.ExternalFlow = true;
			BowlingState.ExternalFinish = () => finishBall;
			var p = session.Pitch;
			ground = new Ground { Centre = p.OnGround(p.Middle), Striker = p.BatsmanEnd, Forward = p.Forward, Right = p.Right, Y = p.GroundY };
			cam = gameObject.AddComponent<MatchCamera>();
			cam.Init(ground, p.OnGround(p.BowlerEnd));
			cam.View = (BatView)Mathf.Clamp(SaveSystem.Data.BatView, 0, 2);
			cam.Set(MatchCamera.Mode.Menu);
			var f = new GameObject("Fielders"); f.transform.SetParent(transform, false);
			field = f.AddComponent<FieldingTeam>();
			var cr = new GameObject("Umpires and non-striker"); cr.transform.SetParent(transform, false);
			crew = cr.AddComponent<Crew>();
			replay = gameObject.AddComponent<Replay>();
			var b = new GameObject("Barriers"); b.transform.SetParent(transform, false);
			barriers = b.AddComponent<BarrierField>();
			dragger = FindAnyObjectByType<TargetDragger>(FindObjectsInactive.Include);
			wicket = FindAnyObjectByType<WicketBreakingSystem>();
			if (wicket != null) wicket.StumpLifetime = 2.6f;
			CameraViewManager.HideTarget = true;
			DarkenSightscreens();
			StyleTarget();
			BuildPitchMark();
			yield return null;
		}

		/// <summary>Dark blue sightscreens on the older grounds keep the HUD readable (the new stadium has its own white ones).</summary>
		private static void DarkenSightscreens()
		{
			foreach (var r in FindObjectsByType<Renderer>())
				foreach (var m in r.sharedMaterials)
				{
					if (m == null || !m.name.StartsWith("M_Sightscreen")) continue;
					var mats = r.sharedMaterials;
					for (int i = 0; i < mats.Length; i++)
						if (mats[i] == m) mats[i] = RuntimeMaterials.Lit(new Color(0.17f, 0.31f, 0.42f), 0.05f);
					r.sharedMaterials = mats;
					break;
				}
		}

		/// <summary>The scene target is a plain grey slab; show a gold disc instead.</summary>
		private void StyleTarget()
		{
			var t = session.Controller.TargetTransform;
			var mf = t != null ? t.GetComponent<MeshFilter>() : null;
			var mr = t != null ? t.GetComponent<MeshRenderer>() : null;
			if (mf == null || mr == null) return;
			var disc = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
			mf.sharedMesh = disc.GetComponent<MeshFilter>().sharedMesh;
			Destroy(disc);
			mr.sharedMaterial = RuntimeMaterials.Unlit(new Color(1f, 0.79f, 0.2f, 0.45f));
		}

		private void BuildPitchMark()
		{
			pitchMark = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
			pitchMark.name = "Pitching spot";
			Destroy(pitchMark.GetComponent<Collider>());
			pitchMark.transform.SetParent(transform, false);
			pitchMark.transform.localScale = new Vector3(0.42f, 0.002f, 0.42f);
			var r = pitchMark.GetComponent<Renderer>();
			r.sharedMaterial = RuntimeMaterials.Unlit(new Color(1f, 0.8f, 0.2f, 0.55f));
			r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
			pitchMark.SetActive(false);
		}

		private void SetPhase(Phase p) { Now = p; PhaseChanged?.Invoke(); }

		private float timeGoal = 1f, timeRate;

		/// <summary>Glides to another pace of time, so nobody sees a gear change.</summary>
		private void EaseTime(float scale, float seconds) { timeGoal = scale; timeRate = Mathf.Abs(scale - liveScale) / Mathf.Max(0.01f, seconds); }

		private void Update()
		{
			if (Paused || timeRate <= 0f) return;
			float rate = timeRate, next = Mathf.MoveTowards(liveScale, timeGoal, rate * Time.deltaTime / Mathf.Max(0.05f, Time.timeScale));
			SetTime(next);
			if (!Mathf.Approximately(next, timeGoal)) timeRate = rate;
		}

		private void SetTime(float scale)
		{
			liveScale = scale; timeRate = 0f;
			if (Paused) return;
			Time.timeScale = scale;
			Time.fixedDeltaTime = 0.02f * Mathf.Clamp(scale, 0.25f, 1f);
		}

		public void SetPaused(bool on)
		{
			if (Now == Phase.Menu || Now == Phase.Result) on = false;
			Paused = on;
			Time.timeScale = on ? 0f : liveScale;
		}

		private void OnApplicationPause(bool away) { if (away && Now != Phase.Menu && Now != Phase.Result) { SetPaused(true); PhaseChanged?.Invoke(); } }

		// =====================================================================
		// Start / stop
		// =====================================================================
		public void Begin(MatchConfig c)
		{
			StopAllCoroutines();
			StartCoroutine(Run(c.Clone()));
		}

		public void QuitToMenu()
		{
			StopAllCoroutines();
			Paused = false;
			SetTime(1f);
			CleanBall();
			finishBall = true;
			if (batter != null) batter.gameObject.SetActive(false);
			replay.Stop(); replay.Pause();
			field.SetVisible(false); crew.SetVisible(false, false);
			barriers.Clear();
			pitchMark.SetActive(false);
			CameraViewManager.HideTarget = true;
			cam.Set(MatchCamera.Mode.Menu);
			GameAudio.CrowdLevel(0.10f);
			SetPhase(Phase.Menu);
		}

		/// <summary>Play the current over out quickly (only offered in matches of five overs or more).</summary>
		public void SimulateOver() { simulateOver = true; if (Now == Phase.Aim) playerBowlTapped = true; }

		private IEnumerator Run(MatchConfig c)
		{
			Config = c; Result = null; First = null; quit = false; simulateOver = false; FreeHit = false;
			CleanHits = Combo = 0; LongestHit = 0f;
			rng = new System.Random(Environment.TickCount);
			Opponent = Teams.Against(c.Opponent, SaveSystem.Data.Batter, SaveSystem.Data.Bowler); oppTurn = -1; oppBowler = "";
			MatchConditions.SetPitch(c.Pitch);
			MatchConditions.SetWeather(c.Weather);
			SetTime(1f);
			CleanBall();
			GameAudio.CrowdLevel(0.22f);
			yield return ToPitchCam(); // past the opening shot, or a ball left over from before
			finishBall = false;
			if (batter == null) batter = BatsmanRig.Spawn(transform);

			bool playerBats = c.PlayerBatsFirst;
			Innings = NewInnings(c, playerBats, 0);
			if (c.Kind == MatchKind.Chase || c.Kind == MatchKind.Defend) Innings.Target = c.RunsNeeded;
			PrepareInnings();
			SetPhase(Phase.Intro);
			yield return Opening();
			yield return PlayInnings();

			if (c.Kind == MatchKind.FullMatch)
			{
				First = Innings;
				Innings = NewInnings(c, !playerBats, First.Runs + 1);
				PrepareInnings();
				SetPhase(Phase.Break);
				yield return Wait(Bot ? 0.3f : 3.5f, true);
				yield return PlayInnings();

				// level scores: one more over each until somebody wins
				while (Innings.Runs == First.Runs)
				{
					Popup?.Invoke("SCORES LEVEL", "SUPER OVER", Gold);
					yield return Wait(2f, true);
					var so = c.Clone(); so.Overs = 1; so.Balls = 0; so.Wickets = 2;
					Config = c = so;
					bool playerNow = Innings.PlayerBatting;
					Innings = NewInnings(so, playerNow, 0); PrepareInnings();
					yield return PlayInnings();
					First = Innings;
					Innings = NewInnings(so, !playerNow, First.Runs + 1); PrepareInnings();
					SetPhase(Phase.Break);
					yield return Wait(2.5f, true);
					yield return PlayInnings();
				}
			}
			Finish();
		}

		private static InningsState NewInnings(MatchConfig c, bool playerBats, int target)
		{
			return new InningsState { PlayerBatting = playerBats, MaxBalls = c.TotalBalls, MaxWickets = c.Wickets, Target = target };
		}

		private void PrepareInnings()
		{
			ballsBowled.Clear(); lastOverBowler = ""; lastDeliveryKey = ""; repeats = 0; Bowler = null;
			order.Clear(); nextBatter = 0;
			if (Innings.PlayerBatting)
			{
				var cards = SaveSystem.OwnedCards(true);
				cards.Sort((a, b) => a.Id == SaveSystem.Data.Batter ? -1 : b.Id == SaveSystem.Data.Batter ? 1 : (b.Power + b.Timing).CompareTo(a.Power + a.Timing));
				foreach (var k in cards) order.Add(new BatterScore { Name = k.Name, Card = k, LeftHanded = k.LeftHanded });
				// lower order: your bowlers can hold a bat, a little
				foreach (var k in SaveSystem.OwnedCards(false))
					order.Add(new BatterScore { Name = k.Name, LeftHanded = k.LeftHanded, Card = new PlayerCard { Id = "tail", Name = k.Name, IsBatter = true, Power = 38, Timing = 42 } });
			}
			else
			{
				foreach (var k in Stars(true)) order.Add(new BatterScore { Name = k.Name, LeftHanded = k.LeftHanded, Body = k.Id });
				for (int i = order.Count; i < 11; i++) order.Add(new BatterScore { Name = OppNames[(i + Config.Opponent) % OppNames.Length], LeftHanded = (i + Config.Opponent) % 4 == 1 });
			}
			Striker = NextBatter();
			NonStriker = Innings.MaxWickets > 1 || Config.Kind == MatchKind.FullMatch ? NextBatter() : null;

			var prefabs = session.Controller.availableBowlerPrefabs;
			bool people = Config.Kind != MatchKind.Barrier && Config.Kind != MatchKind.StumpHunt && Config.Kind != MatchKind.OneBall;
			field.SetVisible(people);
			if (people && prefabs != null && prefabs.Length > 0)
				field.Build(prefabs[prefabs.Length > 2 ? 2 : 0], ground, Innings.PlayerBatting ? Opponent.Kit : BowlingKit());
			if (people && prefabs != null && prefabs.Length > 0)
				crew.Build(prefabs[prefabs.Length > 2 ? 2 : 0], ground, session.Pitch.OnGround(session.Pitch.BowlerEnd), Innings.PlayerBatting ? BattingKit() : Opponent.Kit, Innings.PlayerBatting ? BatCatalog.Find(SaveSystem.Data.Bat).Look : "club");
			crew.SetVisible(people, people && NonStriker != null);
			People = people;
			var air = UnityEngine.Random.insideUnitCircle * (MatchConditions.Weather == WeatherType.Overcast ? 3.2f : 1.8f);
			FieldSim.Wind = new Vector3(air.x, 0f, air.y);
			barriers.Clear();
			if (Config.Kind == MatchKind.Barrier) barriers.Setup(Config, ground);
			cam.Wide = Config.Kind == MatchKind.Barrier;
			if (batter != null)
			{
				batter.gameObject.SetActive(Config.Kind != MatchKind.StumpHunt && Config.Kind != MatchKind.NetsBowl);
				FieldingTeam.Tint(batter.transform, Innings.PlayerBatting ? BattingKit() : Opponent.Kit);
				RightBody(); batter.BatLook = Innings != null && Innings.PlayerBatting ? BatCatalog.Find(SaveSystem.Data.Bat).Look : "club"; batter.TakeGuard(ground, Striker.LeftHanded);
			}
			cam.Set(MatchCamera.Mode.Result);
			ScoreChanged?.Invoke();
		}

		private BatterScore NextBatter()
		{
			if (order.Count == 0) return new BatterScore { Name = "Batter" };
			var b = nextBatter < order.Count ? order[nextBatter] : new BatterScore { Name = order[order.Count - 1].Name, Card = order[order.Count - 1].Card };
			nextBatter++;
			return b;
		}

		private IEnumerator Wait(float seconds, bool skippable = false)
		{
			float t = 0f;
			while (t < seconds)
			{
				t += Time.deltaTime;
				if (skippable && t > 0.4f && !Paused && Input.GetMouseButtonDown(0)) yield break;
				yield return null;
			}
		}

		// =====================================================================
		// Innings
		// =====================================================================
		private IEnumerator PlayInnings()
		{
			while (!Innings.Finished && !quit)
			{
				if (simulateOver) { SimOver(); simulateOver = false; ScoreChanged?.Invoke(); continue; }
				if (Innings.PlayerBatting) yield return ComputerBowls();
				else yield return PlayerBowls();
			}
		}

		private bool NewOver => Innings.Balls % 6 == 0;

		/// <summary>Most balls one bowler may bowl in this innings.</summary>
		private int BowlerLimit
		{
			get
			{
				int overs = Mathf.CeilToInt(Innings.MaxBalls / 6f);
				int have = SaveSystem.OwnedCards(false).Count;
				return Mathf.CeilToInt(overs / (float)Mathf.Clamp(have, 1, 5)) * 6;
			}
		}

		public bool CanChooseBowler => Now == Phase.Aim && !PlayerBatting && (NewOver || Config.Kind == MatchKind.NetsBowl || Config.Kind == MatchKind.StumpHunt);

		public bool BowlerAllowed(PlayerCard c)
		{
			if (Config.Kind == MatchKind.NetsBowl || Config.Kind == MatchKind.StumpHunt) return true;
			ballsBowled.TryGetValue(c.Id, out int n);
			int owned = SaveSystem.OwnedCards(false).Count;
			return n < BowlerLimit && (c.Id != lastOverBowler || owned < 2);
		}

		public void ChooseBowler(PlayerCard c)
		{
			if (!CanChooseBowler || c == null || !BowlerAllowed(c)) return;
			SaveSystem.Data.Bowler = c.Id;
			UseBowler(c);
			ScoreChanged?.Invoke();
		}

		private void AutoBowler()
		{
			var owned = SaveSystem.OwnedCards(false);
			var pick = owned.Find(c => c.Id == SaveSystem.Data.Bowler && BowlerAllowed(c)) ?? owned.Find(BowlerAllowed) ?? owned[0];
			UseBowler(pick);
		}

		/// <summary>The side wears the club shirt of the bowler, or of the chosen batter, once that player has his own body.</summary>
		private Color BowlingKit() => Bowler != null && PlayerBody.Load(Bowler.Action) != null ? Teams.ClubKit(Bowler.Id) : Color.white;
		private static Color BattingKit()
		{
			string id = SaveSystem.Data.Batter;
			return Resources.Load<GameObject>("Players/" + id) != null ? Teams.ClubKit(id) : Color.white;
		}

		private void UseBowler(PlayerCard c)
		{
			Bowler = c; BowlerName = c.Name;
			PlayerBody.Current = c.Action;
			if (Innings != null && !Innings.PlayerBatting) field.Paint(BowlingKit());
			SetBowlerPrefab(c.Prefab);
			StartCoroutine(GiveAction(c.Action));
			float control = PlayerCatalog.Stat(c.Control, SaveSystem.CardLevel(c.Id)) / 100f;
			float half = Mathf.Lerp(0.055f, 0.095f, control) * (c.Bowl == BowlerPower.Miser ? 1.35f : 1f);
			PerfectFrom = 0.80f - half; PerfectTo = 0.80f + half;
		}

		/// <summary>The opposition's named players, without the two the player has picked for himself.</summary>
		private List<PlayerCard> Stars(bool batters)
		{
			var all = batters ? PlayerCatalog.Batters : PlayerCatalog.Bowlers;
			return all.FindAll(c => Opponent.Stars != null && System.Array.IndexOf(Opponent.Stars, c.Id) >= 0 && c.Id != SaveSystem.Data.Batter && c.Id != SaveSystem.Data.Bowler);
		}

		/// <summary>The next bowler of the other side: their named bowlers in turn, with a club bowler in the shared body to make up three.</summary>
		private void NextOppBowler()
		{
			var stars = Stars(false);
			int n = Mathf.Max(3, stars.Count);
			oppTurn = oppTurn < 0 ? rng.Next(n) : (oppTurn + 1) % n;
			bool star = oppTurn < stars.Count;
			var card = star ? stars[oppTurn] : PlayerCatalog.Bowlers[(Config.Opponent * 3 + oppTurn * 5) % PlayerCatalog.Bowlers.Count];
			oppBowler = card.Prefab; oppAction = card.Action; oppBody = star ? card.Action : "";
			BowlerName = star ? card.Name : OppNames[(Config.Opponent + 7 + oppTurn) % OppNames.Length];
		}

		/// <summary>The striker's own body, when he has one; everyone else uses the shared one.</summary>
		private void RightBody()
		{
			string id = Innings != null && Innings.PlayerBatting && Striker != null && Striker.Card != null ? Striker.Card.Id : Innings != null && !Innings.PlayerBatting && Striker != null ? Striker.Body ?? "" : "";
			if (batter == null || batter.Who == id) return;
			bool on = batter.gameObject.activeSelf;
			var look = batter.LookAt;
			Destroy(batter.gameObject);
			batter = BatsmanRig.Spawn(transform, id);
			batter.LookAt = look;
			Eyes();
			batter.gameObject.SetActive(on);
			FieldingTeam.Tint(batter.transform, Innings.PlayerBatting ? BattingKit() : Opponent.Kit);
		}

		/// <summary>Puts the bowler's own action on the body once it exists.</summary>
		private IEnumerator GiveAction(string id)
		{
			yield return null; yield return null;
			var man = session.CurrentBowler;
			var body = man != null ? man.GetComponentInChildren<BowlerAnimationPolish>() : null;
			if (body == null) yield break;
			var action = BowlerAction.Load(id);
			body.UseAction(action != null && action.leftArm == body.LeftArm ? action : null);
		}

		/// <summary>
		/// Waits until the right bowler really stands at his mark. The change is refused while the last bowler is still
		/// finishing his action, which used to leave the other side's bowler on under the new name after a break.
		/// </summary>
		private IEnumerator BowlerReady(string prefab)
		{
			float t = 0f;
			while (!SetBowlerPrefab(prefab) && t < 6f) { t += Time.unscaledDeltaTime; yield return null; }
			if (t >= 6f) Debug.LogWarning("[Match] bowler could not be changed to " + prefab);
		}

		private bool SetBowlerPrefab(string prefab)
		{
			var list = session.Controller.availableBowlerPrefabs;
			for (int i = 0; i < list.Length; i++)
				if (list[i] != null && list[i].name == prefab) return session.ChangeBowler(i);
			return true;
		}

		private IEnumerator ToPitchCam()
		{
			finishBall = true;
			for (float t = 0f; session.State != "PitchCam"; t += Time.unscaledDeltaTime)
			{
				if (session.State == "CameraFollow" || t > 8f) session.StateMachine.TransitionToStateImmediate("PitchCam");
				yield return null;
			}
			finishBall = false;
		}

		private IEnumerator BackToAim()
		{
			yield return ToPitchCam();
			float guard = 0f;
			while (wicket != null && wicket.IsBroken() && guard < 4f) { guard += Time.deltaTime; yield return null; }
			released = wicketBroken = false;
			CleanBall();
		}

		private void CleanBall()
		{
			if (hitBall != null) Destroy(hitBall);
			hitBall = null;
			if (liveBall != null) Destroy(liveBall);
			liveBall = null;
		}

		// ------------------------------------------------------------------ computer bowls, player bats
		private IEnumerator ComputerBowls()
		{
			yield return BackToAim();
			CameraViewManager.HideTarget = true;
			var prefabs = session.Controller.availableBowlerPrefabs;
			if ((NewOver && Innings.Balls != lastBowlerAt) || string.IsNullOrEmpty(oppBowler))
			{
				lastBowlerAt = Innings.Balls;
				NextOppBowler();
			}
			CricketGame.Batting.GearLook.Over = Innings.Balls / 6;
			PlayerBody.Current = oppBody;
			yield return BowlerReady(oppBowler);
			yield return GiveAction(oppAction);
			FieldingTeam.Tint(session.CurrentBowler != null ? session.CurrentBowler.transform : null, Opponent.Kit);
			bool spin = session.CurrentInfo.Category == BowlerCategory.Spin;
			SetField(spin);
			RightBody(); batter.BatLook = Innings != null && Innings.PlayerBatting ? BatCatalog.Find(SaveSystem.Data.Bat).Look : "club"; batter.TakeGuard(ground, Striker.LeftHanded);
			PlaceCrew();
			input.NewBall(); Eyes();
			cam.Set(MatchCamera.Mode.Batting, cam.Current != MatchCamera.Mode.Batting);
			SetPhase(Phase.Aim);

			var plan = AiBrain.Bowl(Config.Difficulty, spin, session.GetDeliveryOptions().Count, rng);
			session.SelectDeliveryByIndex(plan.DeliveryIndex);
			DeliveryPhysics.MovementFactor = Mathf.Lerp(0.45f, 1.0f, Config.Difficulty / 4f);
			PlaceTarget(plan.LengthM, plan.LineOff);
			var prof = DeliveryPhysics.Get(DeliveryPhysics.CurrentStyle(session.CurrentDelivery));
			float wait = Bot ? 0.15f : 0.55f;
			while (wait > 0f) { wait -= Time.deltaTime; input.Poll(); Shuffle(); yield return null; }
			yield return Bowl(Mathf.Lerp(prof.MinSpeed, prof.MaxSpeed, plan.Speed01));
			yield return Live(false, 0.5f);
		}

		private string oppBowler = "", oppAction = "", oppBody = "";
		private int oppTurn = -1;
		private int lastBowlerAt = -1;

		private void Shuffle()
		{
			if (batter != null) batter.Shuffle(ground, OffShift);
		}

		private void SetField(bool spin)
		{
			if (!field.isActiveAndEnabled || Config.Kind == MatchKind.Barrier || Config.Kind == MatchKind.OneBall || Config.Kind == MatchKind.StumpHunt) return;
			float urgency = Urgency();
			var f = urgency > 1.7f ? FieldSim.Defensive : urgency < 0.7f || (Innings.Balls < 6 && Innings.MaxBalls > 24) ? FieldSim.Attacking : FieldSim.Balanced;
			field.Place(f, Striker.LeftHanded, spin, session.Pitch.OnGround(session.Pitch.BowlerEnd));
		}

		private float Urgency()
		{
			if (Innings.Target > 0) return Innings.Needed / (float)Mathf.Max(1, Innings.BallsLeft);
			return Mathf.Lerp(1.55f, 1.15f, Mathf.InverseLerp(6f, 60f, Innings.MaxBalls)) + (Innings.BallsLeft <= 12 ? 0.35f : 0f);
		}

		// ------------------------------------------------------------------ player bowls
		private IEnumerator PlayerBowls()
		{
			yield return BackToAim();
			if (Bowler == null || (NewOver && Innings.Balls != lastPlayerBowlerAt)) { lastPlayerBowlerAt = Innings.Balls; AutoBowler(); }
			yield return BowlerReady(Bowler.Prefab);
			yield return GiveAction(Bowler.Action);
			yield return null; yield return null;
			bool spin = PlayerCatalog.IsSpin(Bowler);
			SetField(spin);
			if (batter != null && batter.gameObject.activeSelf) batter.TakeGuard(ground, Striker.LeftHanded);
			PlaceCrew();
			CameraViewManager.HideTarget = false;
			cam.Release();
			playerBowlTapped = false;
			SetPhase(Phase.Aim);

			PlayerCard shown = null;
			float botWait = 0.4f + (float)rng.NextDouble();
			var speedCtl = session.Controller.SpeedControllerRef;
			while (!playerBowlTapped)
			{
				if (shown != Bowler) { shown = Bowler; yield return null; yield return null; ApplyPaceRange(speedCtl); }
				if (Bot)
				{
					botWait -= Time.deltaTime;
					if (botWait < 0f)
					{
						PlaceTarget(Mathf.Lerp(1.8f, 8.5f, (float)rng.NextDouble()), AiBrain.Gauss(rng) * 0.2f);
						session.SelectDeliveryByIndex(rng.Next(3));
						break;
					}
				}
				yield return null;
			}
			if (simulateOver) { cam.Set(MatchCamera.Mode.Batting); yield break; }

			// Meter: the gold band is ideal, past the red line is a no-ball
			float m = speedCtl.MeterValue;
			noBall = m > NoBallFrom;
			float pace = m >= PerfectFrom && m <= PerfectTo ? 1f : m > 0.5f && !noBall ? 0.6f : 0.3f, quality = pace;
			float control = PlayerCatalog.Stat(Bowler.Control, SaveSystem.CardLevel(Bowler.Id)) / 100f;
			float move = PlayerCatalog.Stat(Bowler.Movement, SaveSystem.CardLevel(Bowler.Id)) / 100f;
			Vector3 t = session.Controller.TargetTransform.position;
			if (noBall) Popup?.Invoke("NO-BALL", "OVERSTEPPED", Red);
			// The meter sets the pace; letting go at the right moment decides swing, turn and accuracy
			void LetGo()
			{
				quality = noBall ? 0.3f : Mathf.Lerp(pace, releaseTimed, 0.6f);
				DeliveryPhysics.MovementFactor = Mathf.Lerp(0.6f, 1.15f, move) * Mathf.Lerp(0.6f, 1f, quality)
					* (Bowler.Bowl == BowlerPower.SwingKing && !spin ? 1.3f : Bowler.Bowl == BowlerPower.TurnMaster && spin ? 1.35f : 1f);
				float err = Mathf.Lerp(0.55f, 0.08f, quality) * Mathf.Lerp(1.2f, 0.7f, control);
				if (Config.Kind != MatchKind.NetsBowl)
					MoveTarget(t + ground.Right * (AiBrain.Gauss(rng) * err * 0.35f) + ground.Forward * (AiBrain.Gauss(rng) * err));
				if (noBall) return;
				if (releaseTimed >= 1f) { Popup?.Invoke("PERFECT RELEASE", "", Gold); GameAudio.Vibrate(); }
			}

			// the same ball again and again gets easier to hit
			string key = session.CurrentDelivery + "/" + Mathf.RoundToInt(LengthOf(t)) + "/" + Mathf.RoundToInt(LineOf(t) * 3f);
			repeats = key == lastDeliveryKey ? repeats + 1 : 0;
			lastDeliveryKey = key;

			yield return Bowl(speedCtl.GetPreciseSpeed(), LetGo);
			float ballQuality = Mathf.Clamp01(quality * 0.55f + move * 0.25f + control * 0.2f - repeats * 0.15f + (Bowler.Bowl == BowlerPower.Partnership && lastWasBoundary ? 0.15f : 0f));
			yield return Live(true, ballQuality);
		}

		private int lastPlayerBowlerAt = -1;
		private bool noBall, lastWasBoundary;

		private void ApplyPaceRange(SpeedController s)
		{
			if (s == null || Bowler == null) return;
			var p = DeliveryPhysics.Get(DeliveryPhysics.CurrentStyle(session.CurrentDelivery));
			float k = (PlayerCatalog.Stat(Bowler.Pace, SaveSystem.CardLevel(Bowler.Id)) - 60f) / 100f;
			float extra = k * (PlayerCatalog.IsSpin(Bowler) ? 0.6f : 1.1f) + (Bowler.Bowl == BowlerPower.Express ? 0.7f : 0f);
			s.UseExternalMeter(p.MinSpeed + extra, p.MaxSpeed + extra);
		}

		/// <summary>The big BOWL button: locks the meter and starts the run-up.</summary>
		public void TapBowl() { if (Now == Phase.Aim && !PlayerBatting) playerBowlTapped = true; }

		public void CycleSide() { if (Now == Phase.Aim && !PlayerBatting) session.ToggleSide(); }

		// ------------------------------------------------------------------ shared
		private float LengthOf(Vector3 p) { return ground.Striker == p ? 0f : session.Pitch.Length - session.Pitch.Along(p); }
		private float LineOf(Vector3 p)
		{
			float right = Vector3.Dot(p - ground.Striker, ground.Right);
			return Striker != null && Striker.LeftHanded ? right : -right;
		}

		private void PlaceTarget(float lengthM, float lineOff)
		{
			Vector3 off = Striker.LeftHanded ? ground.Right : -ground.Right;
			MoveTarget(ground.Striker - ground.Forward * lengthM + off * lineOff);
		}

		/// <summary>Moves the landing spot to the pitch under a finger, slightly above it so it stays visible.</summary>
		public void AimAt(Vector2 screen)
		{
			var pc = session.PitchState != null ? session.PitchState.PitchCamera : null;
			if (pc == null || Now != Phase.Aim || PlayerBatting) return;
			var ray = pc.ScreenPointToRay(screen + Vector2.up * (Screen.height * 0.035f));
			if (new Plane(Vector3.up, new Vector3(0, ground.Y, 0)).Raycast(ray, out float d) && d < 60f) MoveTarget(ray.GetPoint(d));
		}

		private void MoveTarget(Vector3 p)
		{
			var t = session.Controller.TargetTransform;
			if (t == null) return;
			p.y = t.position.y;
			if (dragger != null) { dragger.MoveToPosition(p); p = dragger.GetTargetPosition(); }
			t.position = p;
		}

		/// <summary>Seconds until the player's bowler lets go; -1 outside his run-up.</summary>
		public float ReleaseIn { get; private set; } = -1f;
		public const float ReleaseMark = 0.10f;   // the ideal tap comes this long before release
		private const float ReleasePerfect = 0.055f, ReleaseGood = 0.13f;
		public bool ReleaseTapped { get; private set; }
		private bool releaseTap;
		private float releaseTimed;               // 0..1, how well the last tap was timed

		/// <summary>A tap anywhere during the player's run-up: lets the ball go with more or less control.</summary>
		public void TapRelease() { if (Now == Phase.RunUp && !PlayerBatting && !ReleaseTapped) releaseTap = true; }

		private void WatchRelease(Action done)
		{
			var man = session.CurrentBowler;
			var body = man != null ? man.GetComponentInChildren<BowlerAnimationPolish>() : null;
			ReleaseIn = body != null ? body.ReleaseIn : -1f;
			if (ReleaseTapped || ReleaseIn < 0f) { releaseTap = false; return; }
			if (Bot && ReleaseIn < ReleaseMark + 0.02f) releaseTap = rng.NextDouble() < 0.8;
			if (!releaseTap && ReleaseIn > 0.03f) return;
			ReleaseTapped = true;
			float e = releaseTap ? Mathf.Abs(ReleaseIn - ReleaseMark) : 1f;
			releaseTap = false;
			releaseTimed = e <= ReleasePerfect ? 1f : e <= ReleaseGood ? 0.65f : 0.25f;
			done();
		}

		private IEnumerator Bowl(float speedUnits, Action onRelease = null)
		{
			released = wicketBroken = false;
			ReleaseTapped = releaseTap = false; ReleaseIn = -1f; releaseTimed = 0.65f;
			var s = session.Controller.SpeedControllerRef;
			s.LockAt(speedUnits);
			LastKmh = Mathf.Round(speedUnits * BowlingSession.KmhPerSpeedUnit);
			float guard = 0f;
			while (!session.CanBowl && guard < 3f) { guard += Time.deltaTime; if (Innings.PlayerBatting) { input.Poll(); Shuffle(); } yield return null; }
			session.RequestBowl();
			SetPhase(Phase.RunUp);
			if (People) { field.WalkIn(); crew.WalkIn(); }
			var man = session.CurrentBowler;
			replay.Begin(new[] { batter != null ? batter.transform : null, man != null ? man.transform : null, People ? field.Keeper : null, People ? crew.Partner : null, People ? crew.Umpire : null }, StumpParts(), () => hitBall != null ? hitBall.transform : liveBall != null && liveBall.activeSelf ? liveBall.transform : null);
			guard = 0f;
			bool lifted = false;
			while (!released && guard < 12f)
			{
				guard += Time.deltaTime;
				if (Innings.PlayerBatting) { input.Poll(); Shuffle(); }
				else if (onRelease != null) WatchRelease(onRelease);
				var bowler = session.CurrentBowler;
				if (Innings.PlayerBatting && timeRate <= 0f && liveScale >= 1f)
				{
					var body = bowler != null ? bowler.GetComponentInChildren<BowlerAnimationPolish>() : null;
					if (body != null && body.ReleaseIn > 0f && body.ReleaseIn < 0.32f) EaseTime(BallPace(speedUnits), 0.38f); // a touch of slow motion, in place before he lets go
				}
				if (!lifted && batter != null && batter.gameObject.activeSelf && bowler != null && session.Pitch.Along(bowler.transform.position) > -4f && guard > 0.5f) { lifted = true; batter.Backlift(); }
				yield return null;
			}
			ReleaseIn = -1f;
			if (!released) Debug.LogWarning("[MatchManager] The bowler never released the ball; bowling it again.");
		}

		private const float Lead = 0.20f;      // game seconds before the ball arrives at which the swipe should come: about when it pitches

		/// <summary>How fast time runs while the ball comes to the player, so that a thumb has the time a batter's eye has.</summary>
		private float BallPace(float speedUnits)
		{
			bool spin = session.CurrentInfo.Category == BowlerCategory.Spin;
			float natural = 17.6f / Mathf.Max(3f, DeliveryPhysics.SceneSpeed(speedUnits) * 0.90f);
			float want = Mathf.Lerp(spin ? 1.10f : 0.98f, spin ? 0.85f : 0.64f, Config.Difficulty / 4f);
			if (SaveSystem.Data.Played < 3) want *= 1.12f;
			return Mathf.Clamp(natural / want, 0.45f, 1f);
		}

		/// <summary>From the bowler's hand to the bat.</summary>
		private IEnumerator Live(bool playerBowling, float ballQuality)
		{
			if (!released || liveBall == null) yield break;
			var flight = liveBall.GetComponent<BallFlight>();
			for (int i = 0; i < 5 && flight == null; i++) { yield return null; if (liveBall == null) yield break; flight = liveBall.GetComponent<BallFlight>(); }
			if (flight == null) { Debug.LogError("[MatchManager] The ball has no path."); yield break; }
			SetPhase(Phase.Live);
			if (People) { field.Released(liveBall.transform); crew.Released(liveBall.transform); }
			input.BallReleased();
			var pitch = session.Pitch;
			Vector3 target = flight.BouncePoint;
			bool batting = !playerBowling;
			bool someoneBats = batter != null && batter.gameObject.activeSelf;
			bool spin = session.CurrentInfo.Category == BowlerCategory.Spin;
			BallLife.Turn(liveBall, flight.Spin);
			if (batting)
			{
				if (timeRate <= 0f && liveScale >= 1f) EaseTime(BallPace(LastKmh / BowlingSession.KmhPerSpeedUnit), 0.15f);
				pitchMark.transform.position = new Vector3(target.x, ground.Y + 0.02f, target.z);
				pitchMark.SetActive(true);
			}

			float plane = flight.TimeAt(pitch.Length - 1.55f);  // about where bat meets ball; the stroke then picks its own spot
			float contact = plane;
			var shot = new ShotInput();
			bool decided = false, puffed = false;
			float botError = AiBrain.Gauss(rng) * 0.062f;
			float window = 1f, power = 1f;
			bool placer = false;
			var ball = new BallAtBat { LengthM = LengthOf(target), Kmh = LastKmh, Spin = spin, HardToHit = playerBowling && Bowler != null && Bowler.Bowl == BowlerPower.YorkerAce };
			ball.LineOff = LineOf(flight.At(plane));
			if (someoneBats) batter.LookAt = liveBall.transform;

			// ---- until the ball reaches the bat
			while (liveBall != null && flight.Clock < contact)
			{
				float eta = contact - flight.Clock, toPlane = plane - flight.Clock;
				Vector3 p = liveBall.transform.position;
				if (!puffed && flight.Clock >= flight.BounceAt) { puffed = true; pitchMark.SetActive(false); BallLife.Dust(new Vector3(target.x, ground.Y, target.z), ground.Forward, spin ? 0.8f : 0.5f, PitchDust()); }
				if (!decided && someoneBats && eta < plane * 0.66f && flight.Clock > 0.03f) batter.Read(ball.LengthM, Expected(flight, plane), eta);
				if (People && eta < 0.4f) field.KeeperTakes(p, flight.VelocityAt(flight.Clock));
				if (!decided && someoneBats)
				{
					if (batting)
					{
						bool swing = Time.timeScale > 0f && input.Poll();
						if (Bot && !swing && toPlane <= Lead - botError * Time.timeScale) swing = true;
						if (swing)
						{
							decided = true;
							shot.Swung = true;
							shot.ErrorMs = (Lead - toPlane) / Mathf.Max(0.05f, Time.timeScale) * 1000f;
							shot.Block = input.Tap;
							float angle = Bot ? (float)(rng.NextDouble() * 160 - 80) : FieldAngle(input.ScreenAngle);
							shot.OffAngle = Striker.LeftHanded ? -angle : angle;
							shot.Loft = Bot ? (float)rng.NextDouble() : input.Loft;
							contact = StartSwing(shot, ref ball, flight, plane, Mathf.Lerp(0.09f, 0.16f, Config.Difficulty / 4f));
						}
					}
					else if (toPlane <= 0.24f)
					{
						decided = true;
						shot = AiBrain.Bat(ball, Config.Difficulty, ballQuality, Urgency(), Innings.MaxWickets - Innings.Wickets, rng);
						if (shot.Swung) contact = StartSwing(shot, ref ball, flight, plane, Mathf.Lerp(0.18f, 0.10f, Config.Difficulty / 4f)); else batter.PlayShot("Leave", p, eta);
					}
				}
				else if (batting && Time.timeScale > 0f) input.Poll(); // the swipe may still get longer
				yield return null;
			}
			pitchMark.SetActive(false);

			// ---- contact
			Vector3 at = flight.At(contact);
			ball.LineOff = LineOf(at) - (batting ? OffShift : 0f);
			ball.Height = at.y - ground.Y;
			Vector3 v = flight.VelocityAt(contact) / DeliveryPhysics.Unit, offSide = Striker.LeftHanded ? ground.Right : -ground.Right;
			ball.Velocity = new Vector3(Vector3.Dot(v, offSide), v.y, -Vector3.Dot(v, ground.Forward));
			if (batting && shot.Swung && !shot.Block && !Bot) shot.Loft = input.Loft;

			var result = new ShotResult { Grade = Grade.Leave, Kind = ShotKind.Leave };
			if (someoneBats && !wicketBroken && shot.Swung)
			{
				if (batting && Striker.Card != null)
				{
					int lv = Striker.Card.Id == "tail" ? 1 : SaveSystem.CardLevel(Striker.Card.Id);
					window = ShotModel.Window(Striker.Card, lv) * Mathf.Lerp(1.25f, 0.92f, Config.Difficulty / 4f) * (SaveSystem.Data.Played < 3 ? 1.3f : 1f);
					power = ShotModel.PowerOf(Striker.Card, lv, spin, Innings.Balls, Innings.BallsLeft);
					var bat = BatCatalog.Find(SaveSystem.Data.Bat);
					window *= BatCatalog.WindowOf(bat);
					power *= BatCatalog.PowerOf(bat, spin, Innings.Balls, Innings.BallsLeft);
					placer = Striker.Card.Bat == BatterPower.Placer || bat.Power == BatterPower.Placer;
				}
				else power = Mathf.Lerp(0.90f, 1.02f, Config.Difficulty / 4f);
				result = ShotModel.Resolve(shot, ball, window, power, placer, rng);
				if (batting) { Timing?.Invoke(result.Grade, shot.ErrorMs); if (result.Grade == Grade.Perfect && result.Contact) GameAudio.Vibrate(); }
			}

			if (result.Contact) yield return AfterHit(result, ball, at, batting);
			else yield return AfterMiss(ball, flight, playerBowling, someoneBats, shot.Swung);
			SetTime(1f);
		}

		/// <summary>Where a batter would expect the ball at that moment, from what it is doing now: no more swing, seam or turn.</summary>
		private Vector3 Expected(BallFlight f, float when)
		{
			Vector3 p = f.At(f.Clock), v = f.VelocityAt(f.Clock), q = f.At(when);
			float along = Vector3.Dot(q - p, ground.Forward), pace = Mathf.Max(1f, Vector3.Dot(v, ground.Forward));
			return q + ground.Right * (Vector3.Dot(p - q, ground.Right) + Vector3.Dot(v, ground.Right) * along / pace);
		}

		/// <summary>Chooses the stroke and the exact moment bat meets ball. <paramref name="fooled"/>: share of the late movement he does not follow.</summary>
		private float StartSwing(ShotInput s, ref BallAtBat ball, BallFlight flight, float plane, float fooled)
		{
			var kind = s.Block ? ShotKind.Defence : ShotModel.KindFor(s.OffAngle, ball.LengthM, s.Loft > 0.45f, ball.Spin);
			string clip = batter.Choose(batter.Strokes(kind, s.OffAngle, s.Loft > 0.45f, ball.LengthM, flight.At(plane).y - ground.Y), flight, plane, out float contact);
			ball.Stroke = clip;
			Vector3 at = flight.At(contact);
			ball.MissSide = Mathf.Clamp((LineOf(at) - LineOf(Expected(flight, contact))) * fooled, -0.13f, 0.13f);
			ball.MissHigh = flight.Clock < flight.BounceAt ? Mathf.Clamp((at.y - ground.Y) * (flight.Kick - 1f) * fooled * 2.2f, -0.13f, 0.13f) : 0f;
			float eta = contact - flight.Clock, t = eta;
			if (Mathf.Abs(s.ErrorMs) > ShotModel.EdgeMs) t = s.ErrorMs < 0f ? eta * 0.6f : eta + 0.1f; // visibly early or late
			// the blade goes where he thinks the ball will be: a beaten bat is seen to miss
			Vector3 off = Striker.LeftHanded ? ground.Right : -ground.Right;
			Vector2 gap = batter.PlayShot(clip, at - off * ball.MissSide - Vector3.up * ball.MissHigh, t);
			ball.MissSide += gap.x; ball.MissHigh += gap.y;
			return contact;
		}

		// ------------------------------------------------------------------ after contact
		private IEnumerator AfterHit(ShotResult r, BallAtBat ball, Vector3 at, bool batting)
		{
			SetPhase(Phase.Dead);
			bool left = Striker.LeftHanded;
			EaseTime(1f, 0.45f);
			if (r.Edge) GameAudio.Edge(); else GameAudio.Bat(r.Speed / 36f);

			if (r.ChopOn)
			{
				hitBall = CloneBall(at);
				Vector3 to = ground.Striker + Vector3.up * 0.3f;
				for (float t = 0f; t < 0.12f; t += Time.deltaTime) { hitBall.transform.position = Vector3.Lerp(at, to, t / 0.12f); yield return null; }
				if (wicket != null) wicket.BreakWicket(ground.Forward * 14f, to);
				yield return Wicket("PLAYED ON!", "bowled");
				yield break;
			}

			float el = r.Elevation * Mathf.Deg2Rad;
			Vector3 dir = ground.Direction(r.OffAngle, left);
			Vector3 v = dir * (Mathf.Cos(el) * r.Speed) + Vector3.up * (Mathf.Sin(el) * r.Speed);
			var path = FieldSim.Fly(at, v, ground);
			bool nobody = !field.gameObject.activeInHierarchy || Config.Kind == MatchKind.Barrier || Config.Kind == MatchKind.OneBall;
			bool canCatch = !noBall && !FreeHit;
			var o = FieldSim.Play(path, nobody ? (IList<Vector3>)Array.Empty<Vector3>() : field.Spots, nobody ? (IList<string>)Array.Empty<string>() : field.Names,
				ground, Mathf.Lerp(0.2f, 1f, Config.Difficulty / 4f), canCatch, rng);
			if (Config.Kind == MatchKind.Barrier) barriers.Judge(path, o, Time.time);
			LongestHit = Mathf.Max(LongestHit, o.Carry);

			contactAt = Time.time;
			hitBall = CloneBall(at);
			batter.LookAt = hitBall.transform;
			BallLife.Turn(hitBall, Vector3.Cross(Vector3.up, dir) * (r.Elevation > 8f ? -120f : 90f));
			float runTime = o.Runs > 0 && !o.Four && !o.Six ? Mathf.Clamp((o.EndTime - 0.35f) / o.Runs, 2.35f, 3.1f) : 0f;
			if (!nobody) { field.React(o, hitBall.transform); crew.Watch(hitBall.transform); if (runTime > 0f) { crew.Run(batter, o.Runs, runTime, 0.35f); o.EndTime = Mathf.Max(o.EndTime, 0.35f + o.Runs * runTime + 0.15f); } }
			float throwEnds = o.FieldTime + FieldSim.PickUpTime + FieldSim.ThrowTime(FieldSim.Flat(o.FieldPoint - o.ThrowTo));
			yield return null; // this frame shows the ball on the blade
			cam.FollowBall(hitBall.transform, dir, !batting, o);
			if (r.Speed > 28f) cam.Shake(0.45f);
			bool landed = false; Vector3 throwFrom = o.FieldPoint;
			bool announced = false, fast = false, thrown = false;
			string shotName = r.Edge ? "EDGED!" : ShotModel.NameOf(ball.Stroke, r.Kind, r.Elevation > 14f);

			for (float t = Time.deltaTime; t < o.EndTime; t += Time.deltaTime)
			{
				if (t > 1.4f) replay.Pause(); // the stroke is what the replay shows
				if (!landed && path.FirstBounce != int.MaxValue && t >= path.Time(path.FirstBounce)) { landed = true; BallLife.Dust(path.At(t), dir, 0.35f, new Color(0.45f, 0.5f, 0.3f)); }
				if (t <= o.FieldTime || o.Six || o.Four || o.BarrierHit) hitBall.transform.position = path.At(t);
				else if (o.Fielder < 0) { }
				else if (o.Caught || t < o.FieldTime + FieldSim.PickUpTime)
				{
					// in the hands
					Vector3 palm = field.HandOf(o.Fielder, o.FieldPoint);
					throwFrom = Vector3.Lerp(o.FieldPoint, palm, Mathf.Clamp01((t - o.FieldTime) / 0.12f));
					hitBall.transform.position = throwFrom;
				}
				else
				{
					// thrown in: a true arc, from the hand to the top of the stumps
					if (!thrown) { thrown = true; if (FieldSim.Flat(o.ThrowTo - ground.Striker) < 3f) field.KeeperWaits(o.ThrowTo, throwEnds - t); }
					float total = Mathf.Max(0.1f, throwEnds - o.FieldTime - FieldSim.PickUpTime), k = Mathf.Clamp01((t - o.FieldTime - FieldSim.PickUpTime) / total);
					hitBall.transform.position = Vector3.Lerp(throwFrom, o.ThrowTo, k) + Vector3.up * (0.5f * 9.81f * total * total * k * (1f - k));
				}
				if (!announced && t >= o.FieldTime)
				{
					announced = true;
					if (Config.Kind == MatchKind.Barrier) { }
					else if (o.Six) { Popup?.Invoke("SIX!", $"{shotName}  {o.Carry:0} m", Gold); GameAudio.Cheer(1f); StadiumDirector.Celebrate(hitBall.transform.position); GameAudio.Vibrate(); cam.Shake(0.7f); }
					else if (o.Four) { Popup?.Invoke("FOUR!", shotName, Green); GameAudio.Cheer(0.7f); StadiumDirector.Celebrate(hitBall.transform.position, 0.7f); }
				}
				if (!fast && t > 0.7f && !o.Six && !o.Caught && Input.GetMouseButtonDown(0) && !Paused) { fast = true; SetTime(2.6f); }
				yield return null;
			}
			SetTime(1f);
			Vector3 lastSpot = hitBall.transform.position;

			// ---- score it
			if (Config.Kind == MatchKind.Barrier)
			{
				if (o.BarrierClean) { CleanHits++; Combo++; GameAudio.Cheer(1f); } else { Combo = 0; GameAudio.Groan(); }
				Popup?.Invoke(o.BarrierText, o.Carry > 20f ? $"{o.Carry:0} m" : "", o.BarrierClean ? Gold : Red);
				if (o.Six) { Innings.Sixes++; }
				Count(o.BarrierClean ? "OK" : "x");
				yield return Wait(1.3f, true);
				barriers.NextBall(o.BarrierClean);
				yield break;
			}
			if (Config.Kind == MatchKind.OneBall)
			{
				Popup?.Invoke($"{o.Carry:0.0} m", o.Six ? "WHAT A HIT" : "", Gold);
				Count("1");
				yield return Wait(1.8f, true);
				yield break;
			}

			if (o.Caught)
			{
				if (noBall || FreeHit) { Popup?.Invoke("NOT OUT", noBall ? "NO-BALL" : "FREE HIT", Green); yield return ScoreRuns(0, shotName, o); }
				else yield return Wicket("CAUGHT!", "caught at " + o.FielderName);
				yield break;
			}
			yield return ScoreRuns(o.Runs, shotName, o);
		}

		private IEnumerator ScoreRuns(int runs, string shotName, PlayOutcome o)
		{
			Striker.Runs += runs;
			Innings.Runs += runs;
			if (o.Six) { Innings.Sixes++; if (Innings.PlayerBatting) { SaveSystem.Data.Sixes++; SaveSystem.Data.LongestSix = Mathf.Max(SaveSystem.Data.LongestSix, o.Carry); } }
			if (o.Four) { Innings.Fours++; if (Innings.PlayerBatting) SaveSystem.Data.Fours++; }
			lastWasBoundary = o.Six || o.Four;
			if (!lastWasBoundary)
			{
				string big = runs == 0 ? (o.Dropped ? "DROPPED!" : "NO RUN") : LevelCatalog.Plural(runs, "RUN").Replace("RUNs", "RUNS");
				Popup?.Invoke(big, o.Dropped ? "by " + o.FielderName : shotName, runs == 0 ? White : Green);
			}
			else if (Config.Kind == MatchKind.Endless) GameAudio.Coin();
			Extras(runs.ToString(), true);
			if (runs % 2 == 1) Swap();
			ScoreChanged?.Invoke();
			if (lastWasBoundary) yield return Boundary(o); else { yield return Wait(0.6f, true); yield return Between(runs); }
		}

		private IEnumerator AfterMiss(BallAtBat ball, BallFlight flight, bool playerBowling, bool someoneBats, bool swung)
		{
			SetPhase(Phase.Dead);
			// let the ball go through: it may still hit the pads or the stumps
			EaseTime(1f, 0.6f);
			bool gloved = false, padded = false, lbw = false; Vector3 was = liveBall != null ? liveBall.transform.position : Vector3.zero;
			for (float t = 0f; t < (gloved ? 0.6f : 1.05f) && !wicketBroken; t += Time.deltaTime)
			{
				yield return null;
				if (gloved || liveBall == null || Time.deltaTime <= 0f) continue;
				Vector3 p = liveBall.transform.position, v = (p - was) / Time.deltaTime, before = was; was = p;
				if (!padded && someoneBats && flight.Clock < flight.Duration && batter.Pads(before, p))
				{
					padded = true;
					float pitchedAt = LineOf(flight.BouncePoint);
					lbw = flight.StumpsAt > 0f && pitchedAt > -0.13f && (Mathf.Abs(LineOf(p)) < 0.13f || !swung);
					GameAudio.Bat(0.10f);
					Vector3 back = v / Mathf.Max(0.1f, v.magnitude);
					flight.Deflect(-ground.Forward * (v.magnitude * 0.07f) + ground.Right * ((float)rng.NextDouble() - 0.5f) * 2.4f + Vector3.up * 0.5f + Vector3.up * back.y);
					if (lbw && People) field.Appeal();
				}
				if (padded || !People) continue;
				if (field.KeeperTakes(p, v)) { gloved = true; t = 0f; hitBall = CloneBall(p); GameAudio.Bat(0.12f); StartCoroutine(InGloves(hitBall)); }
			}
			SetTime(1f);
			if (Config.Kind == MatchKind.StumpHunt || Config.Kind == MatchKind.NetsBowl)
			{
				if (wicketBroken && !noBall) { CleanHits++; GameAudio.Cheer(0.9f); Popup?.Invoke("BOWLED HIM!", $"{LastKmh:0} km/h", Gold); }
				else Popup?.Invoke("MISSED", $"{LastKmh:0} km/h", White);
				Count(wicketBroken ? "W" : "0");
				yield return Wait(1.4f, true);
				yield break;
			}
			if (wicketBroken)
			{
				if (noBall || FreeHit) { Popup?.Invoke("NOT OUT", noBall ? "NO-BALL" : "FREE HIT", Green); Extras("0", true); yield return Wait(1.4f, true); }
				else yield return Wicket("BOWLED!", "bowled");
				yield break;
			}
			if (lbw && People)
			{
				if (noBall || FreeHit) { Popup?.Invoke("NOT OUT", noBall ? "NO-BALL" : "FREE HIT", Green); Extras("0", true); yield return Wait(1.4f, true); }
				else yield return Wicket("LBW!", "leg before");
				yield break;
			}
			if (Config.Kind == MatchKind.Barrier || Config.Kind == MatchKind.OneBall) { Combo = 0; Popup?.Invoke(swung ? "MISSED IT" : "NO SHOT", "", White); Count("0"); yield return Wait(1.1f, true); if (Config.Kind == MatchKind.Barrier) barriers.NextBall(false); yield break; }

			lastWasBoundary = false;
			if (!padded && (Mathf.Abs(ball.LineOff) > 0.95f || ball.Height > 1.95f) && Config.Kind != MatchKind.NetsBat)
			{
				Innings.Runs++; Innings.Extras++;
				Innings.ThisOver.Add("Wd");
				Popup?.Invoke("WIDE", "+1", White);
				noBall = false; // one extra per ball
				ScoreChanged?.Invoke();
				if (People && crew.Umpire != null) yield return Scene(MatchCamera.Angle.Umpire, crew.Umpire, crew.Give(Crew.Signal.Wide)); else yield return Wait(1.0f, true);
				yield break;
			}
			Popup?.Invoke(padded ? "ON THE PADS" : swung ? "BEATEN!" : "LEFT ALONE", $"{LastKmh:0} km/h", White);
			Extras("0", true);
			ScoreChanged?.Invoke();
			yield return Wait(0.5f, true);
			yield return Between(0);
		}

		/// <summary>Counts the ball, or adds the no-ball run and awards a free hit.</summary>
		private void Extras(string mark, bool legal)
		{
			if (noBall)
			{
				Innings.Runs++; Innings.Extras++;
				Innings.ThisOver.Add("Nb");
				FreeHit = true;
				noBall = false;
				ScoreChanged?.Invoke();
				return;
			}
			FreeHit = false;
			Count(mark);
		}

		private void Count(string mark)
		{
			if (Innings.Balls % 6 == 0) Innings.ThisOver.RemoveAll(m => true);
			Innings.ThisOver.Add(mark);
			Innings.Balls++;
			Striker.Balls++;
			noBall = false;
			if (!Innings.PlayerBatting && Bowler != null) { ballsBowled.TryGetValue(Bowler.Id, out int n); ballsBowled[Bowler.Id] = n + 1; }
			if (Innings.Balls % 6 == 0)
			{
				Swap();
				if (!Innings.PlayerBatting && Bowler != null) lastOverBowler = Bowler.Id;
			}
			ScoreChanged?.Invoke();
		}

		private void Swap() { if (NonStriker != null) (Striker, NonStriker) = (NonStriker, Striker); }

		private IEnumerator Wicket(string big, string how)
		{
			lastWasBoundary = false;
			bool nets = Config.Kind == MatchKind.NetsBat;
			var outBatter = Striker;
			if (!nets) Innings.Wickets++;
			if (!Innings.PlayerBatting) SaveSystem.Data.WicketsTaken++;
			Popup?.Invoke(big, $"{outBatter.Name}  {outBatter.Runs} ({outBatter.Balls + 1})", Innings.PlayerBatting ? Red : Gold);
			if (Innings.PlayerBatting) GameAudio.Groan(); else GameAudio.Cheer(1f);
			GameAudio.Vibrate();
			if (batter != null && big != "CAUGHT!") batter.PlayOnce("Bowled_Reaction");
			if (People && big != "CAUGHT!") field.Appeal();
			bool overDone = (Innings.Balls + 1) % 6 == 0;
			Count("W");
			if (!nets && !Innings.Finished)
			{
				if (overDone) NonStriker = NextBatterAfterSwap(); else Striker = NextBatter();
			}
			ScoreChanged?.Invoke();
			yield return FallOfWicket(big);
		}

		// Count() has already changed ends, so the batter who is out is now at the other end
		private BatterScore NextBatterAfterSwap()
		{
			var fresh = NextBatter();
			if (NonStriker == null) { Striker = fresh; return null; }
			return fresh;
		}

		private GameObject CloneBall(Vector3 at)
		{
			GameObject go;
			if (liveBall != null)
			{
				liveBall.SetActive(false);
				go = Instantiate(liveBall);
				foreach (var j in go.GetComponentsInChildren<MonoBehaviour>(true)) DestroyImmediate(j);
				foreach (var c in go.GetComponentsInChildren<Collider>(true)) DestroyImmediate(c);
				foreach (var rb in go.GetComponentsInChildren<Rigidbody>(true)) DestroyImmediate(rb);
				Destroy(liveBall);
				liveBall = null;
			}
			else
			{
				go = GameObject.CreatePrimitive(PrimitiveType.Sphere);
				Destroy(go.GetComponent<Collider>());
				go.transform.localScale = Vector3.one * 0.075f;
			}
			go.name = "Ball (hit)";
			go.transform.position = at;
			go.transform.localScale *= 1.25f; // easier to follow on a phone
			go.SetActive(true);
			BallVisuals.Apply(go);
			var tr = go.GetComponent<TrailRenderer>();
			if (tr != null) { tr.time = BallVisuals.BlurTime * 1.6f; tr.Clear(); }
			return go;
		}

		// =====================================================================
		// Quick simulation of an over (long matches)
		// =====================================================================
		private void SimOver()
		{
			int until = Innings.Balls - Innings.Balls % 6 + 6;
			int guard = 0;
			if (!Innings.PlayerBatting && Bowler == null) AutoBowler();
			while (Innings.Balls < until && !Innings.Finished && guard++ < 20)
			{
				int runs = SimBall(Innings.PlayerBatting ? 2 : Config.Difficulty, Innings.PlayerBatting ? 0.3f + Config.Difficulty * 0.12f : 0.6f, Urgency(), Innings.MaxWickets - Innings.Wickets, rng, ground);
				noBall = FreeHit = false;
				if (runs < 0)
				{
					Innings.Wickets++;
					if (!Innings.PlayerBatting) SaveSystem.Data.WicketsTaken++;
					Count("W");
					if (!Innings.Finished) Striker = NextBatter();
				}
				else
				{
					Striker.Runs += runs; Innings.Runs += runs;
					if (runs == 4) Innings.Fours++; if (runs == 6) Innings.Sixes++;
					Count(runs.ToString());
					if (runs % 2 == 1) Swap();
				}
			}
			Popup?.Invoke("OVER SIMULATED", $"{Innings.Runs}/{Innings.Wickets}", White);
		}

		/// <summary>One ball without graphics. Returns runs, or -1 for a wicket. Also used to balance the AI.</summary>
		public static int SimBall(int difficulty, float quality, float urgency, int wicketsLeft, System.Random rng, Ground g)
		{
			bool spin = rng.NextDouble() < 0.4;
			var plan = AiBrain.Bowl(2, spin, 1, rng);
			var b = new BallAtBat { LengthM = plan.LengthM, LineOff = plan.LineOff, Kmh = spin ? 85f : 135f, Spin = spin, Height = 0.6f, MissSide = AiBrain.Gauss(rng) * 0.014f, MissHigh = AiBrain.Gauss(rng) * 0.010f };
			var s = AiBrain.Bat(b, difficulty, quality, urgency, wicketsLeft, rng);
			if (!s.Swung) return Mathf.Abs(b.LineOff) < 0.13f ? -1 : 0;
			var r = ShotModel.Resolve(s, b, 1f, Mathf.Lerp(0.90f, 1.02f, difficulty / 4f), false, rng);
			if (!r.Contact) return Mathf.Abs(b.LineOff) < 0.16f && b.LengthM < 7.5f ? -1 : 0;
			if (r.ChopOn) return -1;
			var place = urgency > 1.7f ? FieldSim.Defensive : FieldSim.Balanced;
			var spots = new List<Vector3>(); var names = new List<string>();
			foreach (var f in place) { spots.Add(g.Spot(f.Angle, f.Distance, false)); names.Add(f.Name); }
			spots.Add(g.Spot(172f, spin ? 3f : 13f, false)); names.Add("keeper");
			spots.Add(g.Striker - g.Forward * 17f); names.Add("bowler");
			float el = r.Elevation * Mathf.Deg2Rad;
			Vector3 v = g.Direction(r.OffAngle, false) * (Mathf.Cos(el) * r.Speed) + Vector3.up * (Mathf.Sin(el) * r.Speed);
			var o = FieldSim.Play(FieldSim.Fly(g.Striker - g.Forward * 1.5f + Vector3.up * 0.6f, v, g), spots, names, g, difficulty / 4f, true, rng);
			return o.Caught ? -1 : o.Runs;
		}

		public Ground GroundInfo => ground;

		// =====================================================================
		// Cameras and scenes between balls
		// =====================================================================
		/// <summary>Fielders, umpires and a partner are out there (not in single-player tasks).</summary>
		public bool People { get; private set; }
		public bool Replaying => replay != null && replay.Playing;
		public string ViewName => PlayerBatting ? (cam.View == BatView.Stumps ? "STUMPS" : cam.View == BatView.BowlerEnd ? "TV" : "HELMET") : CameraViewManager.Instance != null ? CameraViewManager.ViewName(CameraViewManager.Instance.Current) : "";
		private float contactAt;
		private bool skipScenes;

		/// <summary>The camera button: the next place to watch from.</summary>
		public void NextView()
		{
			if (PlayerBatting)
			{
				if (cam.Wide) return;
				cam.View = (BatView)(((int)cam.View + 1) % 3);
				SaveSystem.Data.BatView = (int)cam.View; SaveSystem.Save();
				if (cam.Current == MatchCamera.Mode.Batting) cam.Set(MatchCamera.Mode.Batting);
			}
			else if (CameraViewManager.Instance != null)
			{
				var v = CameraViewManager.Instance.Current;
				CameraViewManager.Instance.SetView(v == CameraView.Auto ? CameraView.Bowler : v == CameraView.Bowler ? CameraView.Broadcast : v == CameraView.Broadcast ? CameraView.SideOn : CameraView.Auto);
			}
			ScoreChanged?.Invoke();
		}

		private void Eyes() { if (batter == null) return; cam.BatterHead = batter.HeadBone; cam.BatterRoot = batter.transform; }

		private bool FromBowler => cam.View == BatView.BowlerEnd && !cam.Wide;
		/// <summary>A swipe is meant as seen: from the bowler's end the ground lies the other way round.</summary>
		/// <summary>The batting controls, for the buttons on the match screen.</summary>
		public BattingInput Bat => input;

		/// <summary>The stroke a swipe in this direction plays (degrees clockwise from up the screen), for the shot guide.</summary>
		public string StrokeFor(float screenAngle)
		{
			float a = Mathf.DeltaAngle(0f, FieldAngle(screenAngle));
			if (Striker != null && Striker.LeftHanded) a = -a;
			bool spin = session.CurrentInfo.Category == BowlerCategory.Spin;
			var kind = ShotModel.KindFor(a, 5f, input.Lofted, spin);
			string clip = BatsmanRig.ClipFor(kind, a, input.Lofted, 5f, 0.6f);
			return ShotModel.NameOf(clip, kind, input.Lofted);
		}

		private float FieldAngle(float screen) => FromBowler ? Mathf.Repeat(screen + 360f, 360f) - 180f : screen;
		/// <summary>Metres the batter has moved to the off side. Screen right is the off side for a right-hander seen from behind the stumps.</summary>
		private float OffShift => (Striker.LeftHanded ? -1f : 1f) * (FromBowler ? -1f : 1f) * input.ScreenShift;

		private void PlaceCrew()
		{
			if (!People) return;
			var man = session.CurrentBowler;
			crew.SetVisible(true, NonStriker != null);
			crew.Place(Striker.LeftHanded, man != null ? session.Pitch.Lateral(man.transform.position) : -1f);
		}

		private IEnumerable<Transform> StumpParts()
		{
			if (wicket == null) yield break;
			foreach (var r in wicket.GetComponentsInChildren<MeshRenderer>(true)) if (r.transform != wicket.transform) yield return r.transform;
		}

		private static Color PitchDust() => MatchConditions.Pitch == PitchType.Green ? new Color(0.55f, 0.52f, 0.36f) : new Color(0.72f, 0.62f, 0.46f);

		private IEnumerator InGloves(GameObject b)
		{
			var tr = b.GetComponent<TrailRenderer>(); if (tr != null) tr.emitting = false;
			while (b != null && b == hitBall) { b.transform.position = Vector3.Lerp(b.transform.position, field.KeeperHand(b.transform.position), 1f - Mathf.Exp(-20f * Time.deltaTime)); yield return null; }
		}

		/// <summary>One camera on somebody for a while; a tap skips this and the scenes after it.</summary>
		private IEnumerator Scene(MatchCamera.Angle a, Transform who, float seconds, Transform ball = null)
		{
			if (skipScenes) yield break;
			cam.Shoot(a, who, ball);
			for (float t = 0f; t < seconds; t += Time.deltaTime)
			{
				yield return null;
				if (t > 0.25f && !Paused && Input.GetMouseButtonDown(0)) { skipScenes = true; yield break; }
			}
		}

		private IEnumerator ShowReplay(float before, float after)
		{
			if (skipScenes || !replay.Play(contactAt - before, contactAt + after, 0.4f, hitBall)) yield break;
			var angles = new[] { MatchCamera.Angle.Front, MatchCamera.Angle.SideOn, MatchCamera.Angle.BehindBowler };
			bool shown = hitBall != null && hitBall.activeSelf; if (shown) hitBall.SetActive(false);
			PhaseChanged?.Invoke();
			cam.Shoot(angles[rng.Next(angles.Length)], batter != null ? batter.transform : null, replay.Ball);
			for (float t = 0f; replay.Playing && t < 8f; t += Time.deltaTime)
			{
				yield return null;
				if (t > 0.25f && !Paused && Input.GetMouseButtonDown(0)) { skipScenes = true; break; }
			}
			replay.Stop();
			if (shown && hitBall != null) hitBall.SetActive(true);
			PhaseChanged?.Invoke();
		}

		/// <summary>He has a face of his own: worth a close-up. Unnamed club players are not.</summary>
		private bool Famous => batter != null && !string.IsNullOrEmpty(batter.Who);
		private Transform BowlerBody => session.CurrentBowler != null ? session.CurrentBowler.transform : null;

		private IEnumerator Opening()
		{
			skipScenes = false;
			if (!People) { yield return Wait(Bot ? 0.3f : 2.6f, true); yield break; }
			yield return Scene(MatchCamera.Angle.Aerial, null, 2.4f);
			yield return Scene(MatchCamera.Angle.LowHero, batter != null ? batter.transform : null, 1.9f);
		}

		/// <summary>After an ordinary ball: now and then a look at the batter, the bowler or the crowd, and always at the end of an over.</summary>
		private IEnumerator Between(int runs)
		{
			skipScenes = false;
			if (!People || Innings.Finished) yield break;
			field.Relax();
			if (Innings.Balls % 6 == 0) { yield return Scene(rng.Next(2) == 0 ? MatchCamera.Angle.Aerial : MatchCamera.Angle.Crowd, null, 1.8f); yield break; }
			int pick = rng.Next(5);
			if (pick == 0 && BowlerBody != null) yield return Scene(MatchCamera.Angle.CloseUp, BowlerBody, 1.5f);
			else if (pick <= 2 && runs == 0 && batter != null) yield return Scene(MatchCamera.Angle.Front, batter.transform, 1.6f);
			else if (pick == 3 && Famous) yield return Scene(MatchCamera.Angle.CloseUp, batter.transform, 1.5f);
		}

		private IEnumerator Boundary(PlayOutcome o)
		{
			skipScenes = false;
			if (!People) { yield return Wait(0.9f, true); yield break; }
			if (crew.Umpire != null) { float s = crew.Give(o.Six ? Crew.Signal.Six : Crew.Signal.Four); yield return Scene(MatchCamera.Angle.Umpire, crew.Umpire, s); }
			if (o.Six || rng.Next(5) < 3) yield return ShowReplay(0.55f, 0.75f);
			if (Innings.Finished || batter == null) yield break;
			yield return Scene(!Famous || rng.Next(3) == 0 ? MatchCamera.Angle.Crowd : MatchCamera.Angle.CloseUp, batter.transform, 1.4f);
		}

		private IEnumerator FallOfWicket(string how)
		{
			skipScenes = false;
			if (!People) { yield return Wait(2.2f, true); yield break; }
			bool caught = how == "CAUGHT!";
			if (!caught) contactAt = Time.time - 0.25f;
			yield return Wait(caught ? 0.6f : 1.0f, true);
			replay.Pause();
			if (caught && crew.Umpire != null) { crew.Give(Crew.Signal.Out); yield return Scene(MatchCamera.Angle.Umpire, crew.Umpire, 1.7f); }
			else if (BowlerBody != null) yield return Scene(MatchCamera.Angle.LowHero, BowlerBody, 1.7f);
			// the stumps are put back first, or the replay would leave them lying
			for (float t = 0f; wicket != null && wicket.IsBroken() && t < 3f && !skipScenes; t += Time.deltaTime) yield return null;
			yield return ShowReplay(caught ? 0.5f : 0.75f, caught ? 0.7f : 0.8f);
			if (batter == null || skipScenes) yield break;
			batter.HandOver(); batter.Body.LookAt = null; batter.Body.LookPoint = null; batter.Body.Hold(Posture.Partner, 0.1f);
			batter.Body.MoveTo(batter.transform.position + (ground.Right * 0.75f - ground.Forward * 0.6f) * 6f, 5f);
			yield return Scene(MatchCamera.Angle.Walk, batter.transform, 2.2f);
		}

		// =====================================================================
		// Result
		// =====================================================================
		private void Finish()
		{
			var c = Config;
			var r = new MatchResult { LevelBefore = SaveSystem.Level };
			var d = SaveSystem.Data;
			int coins = 0, xp = c.Xp;
			var mine = Innings.PlayerBatting ? Innings : First ?? Innings;
			switch (c.Kind)
			{
				case MatchKind.Chase:
					r.Won = Innings.Runs >= Innings.Target;
					r.Detail = r.Won ? $"Won with {LevelCatalog.Plural(Innings.BallsLeft, "ball")} left" : $"Fell {LevelCatalog.Plural(Innings.Needed - 1 < 1 ? 1 : Innings.Needed, "run")} short";
					r.Stars = !r.Won ? 0 : 1 + (Innings.Wickets == 0 ? 1 : 0) + (Innings.BallsLeft >= Mathf.Max(1, Innings.MaxBalls / 7) ? 1 : 0);
					break;
				case MatchKind.Defend:
				{
					r.Won = Innings.Runs < Innings.Target;
					int spare = Innings.Target - Innings.Runs;
					r.Detail = r.Won ? $"Defended with {LevelCatalog.Plural(spare - 1, "run")} to spare" : "They got home";
					r.Stars = !r.Won ? 0 : 1 + (spare > Innings.Target * 0.3f ? 1 : 0) + (Innings.Wickets >= Innings.MaxWickets || spare > Innings.Target * 0.55f ? 1 : 0);
					break;
				}
				case MatchKind.Barrier:
				case MatchKind.StumpHunt:
					r.Won = CleanHits >= c.Goal;
					r.Detail = $"{LevelCatalog.Plural(CleanHits, c.Kind == MatchKind.Barrier ? "clean hit" : "direct hit")} from {Innings.Balls} balls";
					r.Stars = CleanHits >= c.Goal3 ? 3 : CleanHits >= c.Goal2 ? 2 : r.Won ? 1 : 0;
					break;
				case MatchKind.Endless:
					r.Won = Innings.Runs > d.EndlessBest;
					r.Headline = r.Won ? "NEW BEST!" : "INNINGS OVER";
					r.Detail = $"{Innings.Runs} runs   (best {Mathf.Max(Innings.Runs, d.EndlessBest)})";
					d.EndlessBest = Mathf.Max(d.EndlessBest, Innings.Runs);
					coins = Innings.Runs * 4; xp = 10 + Innings.Runs / 2;
					break;
				case MatchKind.OneBall:
					r.Won = LongestHit >= 60f;
					r.Headline = $"{LongestHit:0.0} m";
					r.Detail = LongestHit > d.OneBallBest ? "New personal best" : $"Best {d.OneBallBest:0.0} m";
					d.OneBallBest = Mathf.Max(d.OneBallBest, LongestHit);
					d.OneBallDate = SaveSystem.Today;
					coins = Mathf.RoundToInt(LongestHit * 3f);
					break;
				default:
				{
					bool chased = Innings.PlayerBatting;
					r.Won = chased ? Innings.Runs > First.Runs : First.Runs > Innings.Runs;
					r.Detail = chased == r.Won
						? $"{(r.Won ? "Won" : "Lost")} by {LevelCatalog.Plural(Mathf.Max(1, Innings.MaxWickets - Innings.Wickets), "wicket")}"
						: $"{(r.Won ? "Won" : "Lost")} by {LevelCatalog.Plural(Mathf.Abs(First.Runs - Innings.Runs), "run")}";
					bool big = chased ? Innings.BallsLeft >= Innings.MaxBalls / 5 : First.Runs - Innings.Runs >= c.Overs * 3;
					r.Stars = !r.Won ? 0 : 1 + (big ? 1 : 0) + (mine.Wickets <= mine.MaxWickets / 2 ? 1 : 0);
					break;
				}
			}
			if (string.IsNullOrEmpty(r.Headline)) r.Headline = r.Won ? "YOU WIN!" : "SO CLOSE";
			r.ShowStars = !string.IsNullOrEmpty(c.Id);
			if (coins == 0) coins = r.Won ? c.Coins : Mathf.Max(20, c.Coins / 4);
			coins += SaveSystem.SetStars(c.Id, r.Stars) * 60;
			if (mine.PlayerBatting) { d.Runs += mine.Runs; d.HighScore = Mathf.Max(d.HighScore, mine.Runs); coins += mine.Sixes * 5; }
			d.Played++;
			if (r.Won) d.Won++;
			if (c.Tournament)
			{
				if (!r.Won) { d.TourRound = 0; r.Detail += "   Out of the cup"; }
				else if (d.TourRound >= 3) { d.TourRound = 0; r.Headline = "CHAMPIONS!"; }
				else d.TourRound++;
			}
			r.Coins = coins; r.Xp = r.Won ? xp : xp / 2;
			r.Unlocked = SaveSystem.Reward(coins, r.Xp);
			r.LevelAfter = SaveSystem.Level;
			Result = r;
			if (batter != null && r.Won && mine.PlayerBatting) { batter.gameObject.SetActive(true); FieldingTeam.Tint(batter.transform, Color.white); batter.TakeGuard(ground, false); batter.PlayOnce("Celebrate"); }
			CleanBall();
			CameraViewManager.HideTarget = true;
			cam.Set(MatchCamera.Mode.Result);
			if (r.Won) GameAudio.Cheer(1f); else GameAudio.Groan();
			finishBall = true;
			SetPhase(Phase.Result);
		}
	}
}
