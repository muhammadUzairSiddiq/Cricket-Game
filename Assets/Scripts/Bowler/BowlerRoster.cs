using System.Collections.Generic;

namespace CricketGame.Gameplay
{
	/// <summary>
	/// Display names for the bowler prefabs: invented players (docs/design/ROSTER_PLAN.md), matched to each action.
	/// Prefabs not listed keep their own name.
	/// </summary>
	public static class BowlerRoster
	{
		private static readonly Dictionary<string, string> Names = new Dictionary<string, string>
		{
			// Pace
			{ "L Swing Bowler", "Trent Bolton" }, // left-arm fast, swing
			{ "R Swing Bowler", "Bruce Lee" },         // right-arm fast, swing
			{ "Seam Bowler", "Jimmy Anders" },              // right-arm fast-medium, seam
			// Spin
			{ "Orthodox Spinner", "Rangy Herath" },    // left-arm orthodox
			{ "Wrist Spinner", "Shane Warner" },          // wrist spin
			{ "Leg Spinner", "Yuzi Chahal" },            // right-arm leg spin
			{ "OFF Spinner", "Saeed Ajmer" },             // right-arm off spin
		};

		public static string DisplayName(string prefabName)
		{
			if (string.IsNullOrEmpty(prefabName)) return "-";
			return Names.TryGetValue(prefabName, out var n) ? n : prefabName;
		}
	}
}
