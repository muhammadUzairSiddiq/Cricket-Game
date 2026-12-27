using System.Collections.Generic;
using UnityEngine;

namespace CricketGame.Match
{
	/// <summary>Ball flight after the bat, worked out in full at the moment of contact.</summary>
	public class BallPath
	{
		public const float Dt = 1f / 50f;
		public readonly List<Vector3> Points = new List<Vector3>(480);
		public int FirstBounce = int.MaxValue;
		public float Time(int i) { return i * Dt; }
		public float Duration => Points.Count * Dt;

		public Vector3 At(float t)
		{
			if (Points.Count == 0) return Vector3.zero;
			float f = Mathf.Clamp(t / Dt, 0f, Points.Count - 1);
			int i = Mathf.Min((int)f, Points.Count - 1), j = Mathf.Min(i + 1, Points.Count - 1);
			return Vector3.Lerp(Points[i], Points[j], f - i);
		}

		public void CutAt(int i) { if (i + 1 < Points.Count) Points.RemoveRange(i + 1, Points.Count - i - 1); }
	}

	public class PlayOutcome
	{
		public int Runs;
		public bool Four, Six, Caught, Dropped;
		public int Fielder = -1;
		public string FielderName = "";
		public float FieldTime;          // when a fielder gets the ball (or it crosses the rope)
		public Vector3 FieldPoint, ThrowTo;
		public float EndTime;            // when the ball is dead
		public float Carry;              // metres to the first bounce (or the rope for a six in the stands)
		public bool BarrierClean, BarrierHit;
		public string BarrierText = "";
	}

	/// <summary>Ground geometry in metres round the pitch, taken from the stadium model.</summary>
	public class Ground
	{
		public Vector3 Centre, Striker, Forward, Right;   // Forward = bowler to batter
		public float Y, HalfWidth = 62.2f, HalfLength = 67.2f; // just inside the boundary rope

		/// <summary>1 on the rope, below 1 inside it.</summary>
		public float EdgeFactor(Vector3 p)
		{
			Vector3 d = p - Centre;
			float x = Vector3.Dot(d, Right) / HalfWidth, z = Vector3.Dot(d, Forward) / HalfLength;
			return Mathf.Sqrt(x * x + z * z);
		}

		/// <summary>World direction for an off-side-positive angle measured from straight back past the bowler.</summary>
		public Vector3 Direction(float offAngle, bool leftHanded)
		{
			float r = offAngle * Mathf.Deg2Rad;
			Vector3 off = leftHanded ? Right : -Right;
			return -Forward * Mathf.Cos(r) + off * Mathf.Sin(r);
		}

		public float AngleOf(Vector3 p, bool leftHanded)
		{
			Vector3 d = p - Striker;
			Vector3 off = leftHanded ? Right : -Right;
			return Mathf.Atan2(Vector3.Dot(d, off), Vector3.Dot(d, -Forward)) * Mathf.Rad2Deg;
		}

		public Vector3 Spot(float offAngle, float distance, bool leftHanded)
		{
			Vector3 p = Striker + Direction(offAngle, leftHanded) * distance;
			float e = EdgeFactor(p);
			if (e > 0.95f) p = Centre + (p - Centre) * (0.95f / e);
			p.y = Y;
			return p;
		}
	}

	public static class FieldSim
	{
		public struct Place { public string Name; public float Angle, Distance; public Place(string n, float a, float d) { Name = n; Angle = a; Distance = d; } }

		public static readonly Place[] Balanced =
		{
			new Place("mid-off", 20, 29), new Place("cover", 50, 27), new Place("point", 86, 27), new Place("mid-on", -20, 29),
			new Place("midwicket", -54, 27), new Place("long-on", -24, 61), new Place("deep cover", 64, 60), new Place("fine leg", -142, 52),
			new Place("deep square", -86, 58),
		};
		public static readonly Place[] Attacking =
		{
			new Place("slip", 164, 13), new Place("gully", 128, 15), new Place("mid-off", 20, 27), new Place("cover", 50, 25), new Place("point", 86, 25),
			new Place("mid-on", -20, 27), new Place("midwicket", -54, 25), new Place("fine leg", -142, 52), new Place("deep midwicket", -62, 58),
		};
		public static readonly Place[] Defensive =
		{
			new Place("long-off", 22, 61), new Place("deep cover", 58, 60), new Place("deep point", 92, 58), new Place("long-on", -22, 61),
			new Place("deep midwicket", -58, 60), new Place("deep square", -92, 57), new Place("cover", 42, 27), new Place("midwicket", -42, 27),
			new Place("fine leg", -142, 52),
		};

		private const float RunSpeed = 6.9f, GetGoing = 0.7f, Reaction = 0.30f, FirstRun = 3.0f, NextRun = 2.85f, ThrowSpeed = 27f;
		/// <summary>Seconds from the ball in the fielder's hands to the throw.</summary>
		public const float PickUpTime = 0.62f;

		/// <summary>Breeze over the ground, metres per second. Set per match.</summary>
		public static Vector3 Wind;

		/// <summary>Seconds a throw needs; the arc follows from it.</summary>
		public static float ThrowTime(float distance) => distance / ThrowSpeed * (1f + distance / 420f) + 0.05f;

		/// <summary>Metres a fielder has covered this long after the hit.</summary>
		public static float Covered(float t)
		{
			t -= Reaction;
			if (t <= 0f) return 0f;
			return t < GetGoing ? RunSpeed * t * t / (2f * GetGoing) : RunSpeed * (t - GetGoing * 0.5f);
		}

		/// <summary>
		/// The hit ball: air drag of a real cricket ball, lift from the backspin of a lofted stroke (dip from the topspin of one hit down),
		/// the breeze, a bounce that depends on how hard and how steeply it lands, grip on the turf, then rolling to a stop.
		/// </summary>
		public static BallPath Fly(Vector3 from, Vector3 velocity, Ground g)
		{
			const float drag = 0.0062f, lift = 0.0011f, grip = 0.42f; const int sub = 4;
			var path = new BallPath();
			Vector3 p = from, v = velocity;
			float dt = BallPath.Dt / sub, groundY = g.Y + 0.036f;
			float spin = Mathf.Lerp(-0.6f, 1f, Mathf.InverseLerp(0.02f, 0.45f, velocity.normalized.y));
			bool rolling = false;
			for (int i = 0; i < 560; i++)
			{
				path.Points.Add(p);
				for (int k = 0; k < sub; k++)
				{
					if (rolling)
					{
						float s = new Vector2(v.x, v.z).magnitude, ns = Mathf.Max(0f, s - (1.55f + 0.075f * s + 0.0045f * s * s) * dt); // cut grass and air
						if (ns < 0.2f) return path;
						v = new Vector3(v.x, 0f, v.z) * (ns / Mathf.Max(0.01f, s));
						p += v * dt; p.y = groundY;
						continue;
					}
					Vector3 air = v - Wind; float w = air.magnitude;
					Vector3 a = Vector3.down * 9.81f - air * (drag * w);
					Vector3 side = Vector3.Cross(Vector3.up, air);
					if (side.sqrMagnitude > 1e-4f) a += Vector3.Cross(air, side).normalized * (lift * spin * w * w);
					v += a * dt; p += v * dt;
					if (p.y > groundY || v.y >= 0f) continue;
					p.y = groundY;
					if (path.FirstBounce == int.MaxValue) path.FirstBounce = i + 1;
					// the turf gives more under a hard landing; the ball skids when it lands flat and bites when it lands steeply
					float down = -v.y, e = Mathf.Clamp(0.56f - 0.016f * down, 0.24f, 0.52f);
					float flat = new Vector2(v.x, v.z).magnitude, lose = Mathf.Min(grip * (1f + e) * down, flat * 2f / 7f);
					float left = (flat - lose) / Mathf.Max(0.01f, flat);
					v = new Vector3(v.x * left, down * e, v.z * left); spin = -0.4f;
					if (v.y < 0.55f) { v.y = 0f; rolling = true; }
				}
			}
			return path;
		}

		/// <summary>Finds what happens to the ball: boundary, catch, or fielded and thrown in for runs.</summary>
		public static PlayOutcome Play(BallPath path, IList<Vector3> fielders, IList<string> names, Ground g, float skill, bool canCatch, System.Random rng)
		{
			var o = new PlayOutcome { FieldTime = path.Duration, EndTime = path.Duration };
			int landing = Mathf.Min(path.FirstBounce, path.Points.Count - 1);
			o.Carry = Flat(path.Points[landing] - g.Striker);

			var used = new bool[fielders.Count];
			for (int i = 1; i < path.Points.Count; i++)
			{
				Vector3 b = path.Points[i];
				float t = path.Time(i);
				if (g.EdgeFactor(b) >= 1f)
				{
					bool air = i < path.FirstBounce;
					o.Six = air; o.Four = !air; o.Runs = air ? 6 : 4;
					o.FieldTime = t; o.FieldPoint = b;
					if (!air) { path.CutAt(Mathf.Min(path.Points.Count - 1, i + 12)); }
					o.EndTime = Mathf.Min(path.Duration, t + (air ? 2.6f : 1.2f));
					return o;
				}
				if (b.y - g.Y > 2.5f) continue;
				for (int f = 0; f < fielders.Count; f++)
				{
					if (used[f]) continue;
					float dist = Flat(b - fielders[f]);
					float reach = 1.05f + Covered(t);
					if (dist > reach) continue;
					float speed = (path.Points[i] - path.Points[i - 1]).magnitude / BallPath.Dt;
					bool air = i < path.FirstBounce;
					if (air && canCatch)
					{
						float stretch = Mathf.Clamp01(dist / Mathf.Max(1.1f, reach));
						float p = 0.97f - 0.22f * stretch - 0.45f * Mathf.InverseLerp(20f, 34f, speed) * Mathf.InverseLerp(1.6f, 0.5f, t);
						p *= Mathf.Lerp(0.86f, 1f, skill);
						if (rng.NextDouble() < p)
						{
							o.Caught = true; o.Fielder = f; o.FielderName = names[f]; o.FieldTime = t; o.FieldPoint = b; o.EndTime = t + 1.8f;
							path.CutAt(i);
							return o;
						}
						o.Dropped = true; o.FielderName = names[f];
						used[f] = true;
						continue;
					}
					// Hit hard and close: it can beat the fielder
					if (t < 1.5f && speed > 24f && dist > 0.8f && rng.NextDouble() < 0.38f) { used[f] = true; continue; }
					o.Fielder = f;
					if (!o.Dropped) o.FielderName = names[f];
					o.FieldTime = t + (o.Dropped ? 1.0f : 0f);
					o.FieldPoint = b;
					path.CutAt(i);
					Vector3 other = g.Striker - g.Forward * 17.7f;
					bool near = Flat(b - g.Striker) <= Flat(b - other);
					o.ThrowTo = (near ? g.Striker + g.Forward * 0.5f : other - g.Forward * 0.5f) + Vector3.up * 0.95f;
					float back = ThrowTime(Flat(b - o.ThrowTo));
					float total = o.FieldTime + PickUpTime + back;
					o.Runs = total < FirstRun ? 0 : Mathf.Clamp(1 + Mathf.FloorToInt((total - FirstRun) / NextRun), 0, 3);
					o.EndTime = o.FieldTime + PickUpTime + back + 0.25f;
					return o;
				}
			}
			o.FieldPoint = path.Points[path.Points.Count - 1];
			o.Runs = Mathf.Clamp(Mathf.FloorToInt(path.Duration / NextRun), 0, 3);
			return o;
		}

		public static float Flat(Vector3 v) { v.y = 0f; return v.magnitude; }
	}
}
