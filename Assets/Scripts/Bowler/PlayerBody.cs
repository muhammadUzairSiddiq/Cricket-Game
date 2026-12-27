using UnityEngine;

namespace CricketGame.Gameplay
{
	/// <summary>
	/// Each player's own body. A finished body is a bowler prefab in Resources/Bowlers named like his action
	/// (bowl_idris); the bowling prefab he belongs to is used until his body exists.
	/// </summary>
	public static class PlayerBody
	{
		/// <summary>Whose body the next spawned bowler wears (action name), or empty.</summary>
		public static string Current = "";

		public static GameObject Load(string action) => string.IsNullOrEmpty(action) ? null : Resources.Load<GameObject>("Bowlers/" + action);

		public static GameObject For(GameObject prefab)
		{
			var own = Load(Current);
			return own != null ? own : Club(prefab);
		}

		/// <summary>The unnamed club player who bowls in this style; the old body only if he has not been imported.</summary>
		public static GameObject Club(GameObject prefab)
		{
			var club = prefab == null ? null : Resources.Load<GameObject>("Bowlers/club_" + prefab.name);
			return club != null ? club : prefab;
		}
	}
}
