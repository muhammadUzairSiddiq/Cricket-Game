using System.Collections.Generic;

namespace CricketGame.Gameplay
{
	/// <summary>
	/// Display names for the bowler prefabs: the Pakistan attack, matched to each prefab's bowling action.
	/// Prefabs not listed keep their own name.
	/// </summary>
	public static class BowlerRoster
	{
		private static readonly Dictionary<string, string> Names = new Dictionary<string, string>
		{
			// Pace
			{ "L Swing Bowler", "Shaheen Shah Afridi" }, // left-arm fast, swing
			{ "R Swing Bowler", "Naseem Shah" },         // right-arm fast, swing
			{ "Seam Bowler", "Hasan Ali" },              // right-arm fast-medium, seam
			// Spin
			{ "Orthodox Spinner", "Mohammad Nawaz" },    // left-arm orthodox
			{ "Wrist Spinner", "Abrar Ahmed" },          // wrist spin
			{ "Leg Spinner", "Shadab Khan" },            // right-arm leg spin
			{ "OFF Spinner", "Sajid Khan" },             // right-arm off spin
		};

		public static string DisplayName(string prefabName)
		{
			if (string.IsNullOrEmpty(prefabName)) return "-";
			return Names.TryGetValue(prefabName, out var n) ? n : prefabName;
		}
	}
}
