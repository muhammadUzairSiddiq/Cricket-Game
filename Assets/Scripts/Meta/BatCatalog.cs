using System.Collections.Generic;

namespace CricketGame.Meta
{
	/// <summary>A bat to collect. Its power works on top of the batter's own power.</summary>
	public class BatCard
	{
		public string Id, Name, PowerText, Look; // Look = Resources/Gear/Bat_<Look>
		public BatterPower Power;
		public Rarity Rarity;
		public int UnlockLevel, Price;
	}

	/// <summary>Every bat (docs/design/ROSTER_PLAN.md, section 8). One mesh, a texture each.</summary>
	public static class BatCatalog
	{
		public static readonly List<BatCard> All = new List<BatCard>
		{
			Make("club", "Club", BatterPower.None, "Honest starter bat", Rarity.Common, 1, 0),
			Make("nova", "Nova", BatterPower.Opener, "+12% power in the first 6 balls", Rarity.Common, 4, 1800),
			Make("frostline", "Frostline", BatterPower.Anchor, "Wider timing window", Rarity.Rare, 8, 4500),
			Make("serpent", "Serpent", BatterPower.SpinHitter, "+12% power against spin", Rarity.Rare, 12, 6500),
			Make("stormbird", "Stormbird", BatterPower.PaceHitter, "+10% power against pace", Rarity.Epic, 17, 13000),
			Make("shadow", "Shadow", BatterPower.Placer, "Shots go where you aim", Rarity.Epic, 22, 20000),
			Make("ember", "Ember", BatterPower.Finisher, "+15% power in the last 6 balls", Rarity.Epic, 26, 26000),
			Make("crown", "Crown", BatterPower.AllRound, "+5% power and a wider timing window, always", Rarity.Legend, 33, 55000),
		};

		private static BatCard Make(string look, string name, BatterPower p, string text, Rarity r, int level, int price)
		{
			return new BatCard { Id = "gear_" + look, Look = look, Name = name, Power = p, PowerText = text, Rarity = r, UnlockLevel = level, Price = price };
		}

		public static BatCard Find(string id) => All.Find(b => b.Id == id) ?? All[0];

		public static float PowerOf(BatCard b, bool spin, int ballsFaced, int ballsLeft)
		{
			switch (b.Power)
			{
				case BatterPower.Opener: return ballsFaced < 6 ? 1.12f : 1f;
				case BatterPower.SpinHitter: return spin ? 1.12f : 1f;
				case BatterPower.PaceHitter: return spin ? 1f : 1.10f;
				case BatterPower.Finisher: return ballsLeft <= 6 ? 1.15f : 1f;
				case BatterPower.AllRound: return 1.05f;
				default: return 1f;
			}
		}

		public static float WindowOf(BatCard b) => b.Power == BatterPower.Anchor ? 1.12f : b.Power == BatterPower.AllRound ? 1.05f : 1f;
	}
}
