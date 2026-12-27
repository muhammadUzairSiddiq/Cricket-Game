using System.Collections.Generic;
using UnityEngine;
using CricketGame.Gameplay;
using CricketGame.Match;

namespace CricketGame.Meta
{
	/// <summary>All designed content: quick tasks, barrier tasks and the 40-level career.</summary>
	public static class LevelCatalog
	{
		public const int CareerLevels = 40;

		// ------------------------------------------------------------------ quick tasks
		public static readonly List<MatchConfig> Tasks = new List<MatchConfig>
		{
			Chase("task_01", "WARM-UP CHASE", "An easy start. Find the gaps and get home.", 12, 12, 3, 0),
			Chase("task_02", "LAST OVER", "Nine to win, six balls to go.", 9, 6, 2, 0),
			Chase("task_03", "TWO TO GO", "Two wickets left and the crowd is on its feet.", 18, 12, 2, 1),
			Defend("task_04", "DEFEND IT", "Seven runs to protect in the last over. You have the ball.", 7, 6, 2, 0),
			Chase("task_05", "LAST PAIR", "Nine down. No second chances.", 12, 9, 1, 1),
			Chase("task_06", "FOUR TO GLORY", "Nineteen from the final over. Swing hard.", 19, 6, 2, 1),
			Chase("task_07", "SEMI-FINAL HEIST", "Eighteen needed from six with one wicket in hand.", 18, 6, 1, 2),
			Defend("task_08", "HOLD YOUR NERVE", "Ten to defend against a set batter.", 10, 6, 1, 2),
			Chase("task_09", "NINE DOWN MIRACLE", "Nine wickets down, 30 needed. Only one player can do this.", 30, 18, 1, 2, PitchType.Dusty),
			Chase("task_10", "EIGHT-BALL MIRACLE", "Twenty-eight from eight balls.", 28, 8, 2, 2),
			Defend("task_11", "TURNING TRACK", "Fifteen from twelve on a dry turner. Bring on the spinners.", 15, 12, 3, 3, PitchType.Dusty),
			Chase("task_12", "GREEN MONSTER", "Fast bowlers, a green top and a grey sky.", 24, 12, 2, 3, PitchType.Green, WeatherType.Overcast),
			Chase("task_13", "FIVE IN A ROW", "Twenty-eight from five. Sixes only.", 28, 5, 1, 3),
			Chase("task_14", "THE LONG CLIMB", "Sixty from five overs, three wickets left.", 60, 30, 3, 3),
			Defend("task_15", "ICE COLD", "Four to defend in six balls.", 4, 6, 2, 4),
			Chase("task_16", "ONE MAN ARMY", "One wicket. Forty-five needed from three overs.", 45, 18, 1, 4),
		};

		private static MatchConfig Chase(string id, string title, string story, int runs, int balls, int wickets, int diff,
			PitchType pitch = PitchType.Standard, WeatherType weather = WeatherType.SunnyCloudy)
		{
			return new MatchConfig { Id = id, Title = title, Story = story, Kind = MatchKind.Chase, RunsNeeded = runs, Balls = balls, Wickets = wickets,
				Difficulty = diff, Pitch = pitch, Weather = weather, Opponent = title.Length, Coins = 120 + diff * 60, Xp = 30 + diff * 10 };
		}

		private static MatchConfig Defend(string id, string title, string story, int runs, int balls, int wickets, int diff,
			PitchType pitch = PitchType.Standard, WeatherType weather = WeatherType.SunnyCloudy)
		{
			var c = Chase(id, title, story, runs, balls, wickets, diff, pitch, weather);
			c.Kind = MatchKind.Defend;
			c.PlayerBatsFirst = false;
			return c;
		}

		// ------------------------------------------------------------------ barrier tasks
		public static readonly List<MatchConfig> Barriers = new List<MatchConfig>
		{
			Bar("bar_01", "CLEAR THE WALL", "Hit over the wall without touching it.", BarrierType.Wall, 38, 5, 8, 2, 4, 6, 0),
			Bar("bar_02", "TALLER WALL", "Same idea, more height.", BarrierType.Wall, 45, 9, 8, 2, 4, 6, 1),
			Bar("bar_03", "THROUGH THE RINGS", "Send the ball through any ring.", BarrierType.Rings, 34, 9, 10, 1, 3, 5, 0),
			Bar("bar_04", "MOVING GATE", "The gap slides. Pick your moment.", BarrierType.MovingGate, 42, 14, 10, 2, 4, 6, 1),
			Bar("bar_05", "NO-FLY ZONE", "Red zones are closed. Clear the rope elsewhere.", BarrierType.NoFlyZone, 50, 40, 10, 2, 4, 6, 1),
			Bar("bar_06", "COMBO WALL", "The wall grows after every clean hit.", BarrierType.ComboWall, 40, 5, 10, 3, 5, 7, 1),
			Bar("bar_07", "ROOFTOP", "Land it on the gold zone in the stands.", BarrierType.RoofTarget, 72, 0, 10, 1, 3, 5, 1),
			Bar("bar_08", "SKY WALL", "Only a perfect strike gets over this one.", BarrierType.Wall, 48, 16, 8, 2, 3, 5, 2),
			Bar("bar_09", "FAR RINGS", "The rings have moved back.", BarrierType.Rings, 46, 13, 10, 1, 2, 4, 2),
			Bar("bar_10", "FINAL COMBO", "Quick bowling and a growing wall.", BarrierType.ComboWall, 45, 8, 12, 4, 6, 8, 3),
		};

		private static MatchConfig Bar(string id, string title, string story, BarrierType type, float dist, float height, int balls,
			int g1, int g2, int g3, int diff)
		{
			return new MatchConfig { Id = id, Title = title, Story = story, Kind = MatchKind.Barrier, Barrier = type, BarrierDistance = dist,
				BarrierHeight = height, Balls = balls, Wickets = 99, Goal = g1, Goal2 = g2, Goal3 = g3, Difficulty = diff,
				Opponent = title.Length, Coins = 130 + diff * 60, Xp = 30 + diff * 10 };
		}

		// ------------------------------------------------------------------ career
		/// <summary>Career level n (0-based). Kinds rotate, numbers climb, every 5th level is a full match.</summary>
		public static MatchConfig Career(int n)
		{
			int stage = n / 8;                       // 0..4
			int step = n % 5;
			int diff = Mathf.Clamp(n / 9, 0, 4);
			MatchConfig c;
			switch (step)
			{
				case 0:
				{
					int balls = 6 + 6 * Mathf.Min(3, n / 10 + 1);
					float rpb = 0.85f + n * 0.022f;  // 5 an over at the start, 10 an over at the end
					c = Chase("", "CHASE", "", Mathf.RoundToInt(balls * rpb) + 1, balls, Mathf.Max(1, 3 - stage / 2), diff);
					break;
				}
				case 1:
					c = new MatchConfig { Kind = MatchKind.StumpHunt, Title = "STUMP HUNT", Balls = 6 + stage, Wickets = 99,
						Goal = 1 + stage / 2, Goal2 = 2 + stage / 2, Goal3 = 3 + stage / 2, PlayerBatsFirst = false };
					break;
				case 2:
				{
					int balls = 6 + 6 * Mathf.Min(2, n / 14 + 1);
					float rpb = 1.75f - n * 0.012f;  // less to protect as levels rise
					c = Defend("", "DEFEND", "", Mathf.RoundToInt(balls * rpb), balls, 3, diff);
					break;
				}
				case 3:
				{
					c = Barriers[(n / 5) % Barriers.Count].Clone();
					c.Difficulty = Mathf.Max(c.Difficulty, diff);
					break;
				}
				default:
					c = new MatchConfig { Kind = MatchKind.FullMatch, Title = "MATCH DAY", Overs = Mathf.Min(5, 1 + n / 10), Wickets = Mathf.Min(5, 2 + n / 10),
						PlayerBatsFirst = (n / 5) % 2 == 0 };
					break;
			}
			c.Id = "career_" + (n + 1);
			c.CareerLevel = n;
			c.Difficulty = Mathf.Max(diff, c.Difficulty);
			c.Opponent = n / 5;
			c.Pitch = (PitchType)((n / 3) % 4);
			c.Weather = (WeatherType)((n / 2 + 1) % 4);
			c.Coins = 100 + n * 25;
			c.Xp = 45 + n * 5;
			c.Story = Describe(c);
			return c;
		}

		public static int CareerReached
		{
			get
			{
				int n = 0;
				while (n < CareerLevels && SaveSystem.StarsFor("career_" + (n + 1)) > 0) n++;
				return n;
			}
		}

		public static string Describe(MatchConfig c)
		{
			switch (c.Kind)
			{
				case MatchKind.Chase: return $"Score {c.RunsNeeded} from {c.TotalBalls} balls. {Plural(c.Wickets, "wicket")} left.";
				case MatchKind.Defend: return $"Stop them scoring {c.RunsNeeded} in {c.TotalBalls} balls.";
				case MatchKind.Barrier: return $"{Plural(c.Goal, "clean hit")} from {c.TotalBalls} balls. 3 stars: {c.Goal3}.";
				case MatchKind.StumpHunt: return $"Hit the stumps {Plural(c.Goal, "time")} in {c.TotalBalls} balls. 3 stars: {c.Goal3}.";
				case MatchKind.FullMatch: return $"{Plural(c.Overs, "over")} a side, {Plural(c.Wickets, "wicket")} each.";
				case MatchKind.Endless: return "Bat until you are out. How far can you go?";
				case MatchKind.OneBall: return "One ball. Hit it as far as you can.";
				case MatchKind.NetsBat: return "No score, no pressure. Practise your timing.";
				default: return "Bowl freely with every delivery.";
			}
		}

		public static string Plural(int n, string word) { return n + " " + word + (n == 1 ? "" : "s"); }

		// ------------------------------------------------------------------ other modes
		public static MatchConfig Quick(int overs, int difficulty, bool batFirst)
		{
			int wickets = overs <= 1 ? 2 : overs <= 2 ? 3 : overs <= 5 ? 5 : 10;
			return new MatchConfig { Title = overs == 1 ? "SUPER OVER" : overs + "-OVER MATCH", Kind = MatchKind.FullMatch, Overs = overs, Wickets = wickets,
				Difficulty = difficulty, PlayerBatsFirst = batFirst, Opponent = Random.Range(0, 100), Pitch = (PitchType)Random.Range(0, 4),
				Weather = (WeatherType)Random.Range(0, 4), Coins = 60 + overs * 45 + difficulty * 50, Xp = 20 + overs * 12 + difficulty * 8 };
		}

		public static readonly string[] RoundNames = { "QUARTER-FINAL", "SEMI-FINAL", "FINAL" };

		public static MatchConfig TournamentRound(int round, int overs, int seed)
		{
			var c = Quick(overs, Mathf.Clamp(round + 1, 1, 4), (seed + round) % 2 == 0);
			c.Title = RoundNames[Mathf.Clamp(round, 0, 2)];
			c.Tournament = true;
			c.Opponent = seed + round * 2;
			c.Pitch = (PitchType)((seed + round) % 4);
			c.Coins = new[] { 200, 400, 1200 }[Mathf.Clamp(round, 0, 2)] * (overs >= 5 ? 2 : 1);
			return c;
		}

		public static MatchConfig Endless() { return new MatchConfig { Title = "ENDLESS", Kind = MatchKind.Endless, Balls = 9999, Wickets = 1, Difficulty = 1, Coins = 0, Xp = 0, Opponent = 3 }; }
		public static MatchConfig OneBall() { return new MatchConfig { Title = "ONE-BALL DAILY", Kind = MatchKind.OneBall, Balls = 1, Wickets = 99, Difficulty = 1, Coins = 0, Xp = 20, Opponent = 4 }; }
		public static MatchConfig Nets(bool bat) { return new MatchConfig { Title = bat ? "BATTING NETS" : "BOWLING NETS", Kind = bat ? MatchKind.NetsBat : MatchKind.NetsBowl, Balls = 9999, Wickets = 999, Difficulty = 0, Coins = 0, Xp = 0, PlayerBatsFirst = bat, Opponent = 1 }; }
	}
}
