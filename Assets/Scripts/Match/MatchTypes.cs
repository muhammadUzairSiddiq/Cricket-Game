using System.Collections.Generic;
using UnityEngine;
using CricketGame.Gameplay;

namespace CricketGame.Match
{
	public enum MatchKind
	{
		FullMatch,   // two innings
		Chase,       // player bats after a set target
		Defend,      // player bowls and protects a total
		Barrier,     // six-hitting past obstacles
		Endless,     // bat until out
		OneBall,     // one ball, longest hit
		StumpHunt,   // bowl at undefended stumps
		NetsBat,
		NetsBowl
	}

	public enum BarrierType { Wall, Rings, MovingGate, NoFlyZone, ComboWall, RoofTarget }

	/// <summary>Everything needed to start a game, whichever mode it comes from.</summary>
	public class MatchConfig
	{
		public string Id = "";            // progress key for stars; empty = none
		public string Title = "";
		public string Story = "";
		public MatchKind Kind;
		public int Overs = 1;
		public int Wickets = 2;
		public bool PlayerBatsFirst = true;
		public int Difficulty = 1;        // 0 easy .. 4 expert
		public int Opponent;
		public PitchType Pitch = PitchType.Standard;
		public WeatherType Weather = WeatherType.SunnyCloudy;

		// Chase / Defend
		public int RunsNeeded;
		public int Balls;                 // balls left (overrides Overs when > 0)

		// Barrier / StumpHunt
		public BarrierType Barrier;
		public float BarrierDistance = 45f, BarrierHeight = 6f;
		public int Goal = 3;              // clean hits needed for one star
		public int Goal2, Goal3;

		public int Coins = 100, Xp = 30;
		public int CareerLevel = -1;
		public bool Tournament;

		public int TotalBalls => Balls > 0 ? Balls : Overs * 6;
		public bool PlayerBatsOnly => Kind == MatchKind.Chase || Kind == MatchKind.Barrier || Kind == MatchKind.Endless || Kind == MatchKind.OneBall || Kind == MatchKind.NetsBat;
		public MatchConfig Clone() { return (MatchConfig)MemberwiseClone(); }
	}

	public class InningsState
	{
		public bool PlayerBatting;
		public int Runs, Wickets, Balls, MaxBalls, MaxWickets, Extras, Fours, Sixes;
		public int Target;                    // 0 = setting a total
		public readonly List<string> ThisOver = new List<string>();
		public string Overs => $"{Balls / 6}.{Balls % 6}";
		public int BallsLeft => Mathf.Max(0, MaxBalls - Balls);
		public int Needed => Mathf.Max(0, Target - Runs);
		public bool Finished => Wickets >= MaxWickets || (MaxBalls > 0 && Balls >= MaxBalls) || (Target > 0 && Runs >= Target);
	}

	public class MatchResult
	{
		public bool Won, Tied;
		public string Headline = "", Detail = "";
		public int Stars, Coins, Xp;
		public bool ShowStars;
		public List<Meta.PlayerCard> Unlocked = new List<Meta.PlayerCard>();
		public int LevelBefore, LevelAfter;
	}
}
