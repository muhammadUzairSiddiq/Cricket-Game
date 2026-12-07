using UnityEngine;

namespace CricketGame.Gameplay
{
	/// <summary>
	/// Resolves the pitch layout (bowler end, batsman end, direction, ground height, metre scale)
	/// from the scene once, so cameras and markers can be placed in real cricket distances.
	/// </summary>
	public class PitchGeometry
	{
		/// <summary>Regulation distance between the two sets of stumps, in metres.</summary>
		public const float RegulationPitchLength = 20.12f;

		public Vector3 BowlerEnd { get; private set; }   // base of the bowler-end stumps
		public Vector3 BatsmanEnd { get; private set; }  // base of the striker-end stumps
		public Vector3 Forward { get; private set; }     // bowler -> batsman, flat
		public Vector3 Right { get; private set; }       // to the right of a bowler facing the batsman
		public float GroundY { get; private set; }
		public float Length { get; private set; }
		/// <summary>World units per real metre.</summary>
		public float Unit { get; private set; }
		public Vector3 Middle => (BowlerEnd + BatsmanEnd) * 0.5f;
		public bool IsValid { get; private set; }

		public static PitchGeometry Resolve(BowlingController controller)
		{
			var g = new PitchGeometry();
			if (controller == null) return g;

			Transform target = controller.TargetTransform;
			float groundY = target != null ? target.position.y : 0f;

			// Bowler end
			Vector3 bowlEnd;
			if (controller.UmpireWicket != null)
			{
				bowlEnd = controller.UmpireWicket.position;
			}
			else
			{
				Transform spawn = controller.GetCurrentBowlerSpawnPosition();
				bowlEnd = spawn != null ? spawn.position : Vector3.zero;
			}

			// Batsman end: explicit reference, else the wicket system farthest from the bowler end
			Vector3 batEnd = Vector3.zero;
			bool haveBat = false;
			if (controller.BatsmanWicket != null)
			{
				batEnd = controller.BatsmanWicket.position;
				haveBat = true;
			}
			else
			{
				var wickets = Object.FindObjectsByType<WicketBreakingSystem>(FindObjectsInactive.Include, FindObjectsSortMode.None);
				float best = -1f;
				foreach (var w in wickets)
				{
					float d = FlatDistance(w.transform.position, bowlEnd);
					if (d > best)
					{
						best = d;
						batEnd = w.transform.position;
						haveBat = true;
					}
				}
			}
			if (!haveBat && target != null)
			{
				Vector3 dir = Flat(target.position - bowlEnd).normalized;
				batEnd = target.position + dir * 4f;
				haveBat = true;
			}

			bowlEnd.y = groundY;
			batEnd.y = groundY;

			Vector3 fwd = Flat(batEnd - bowlEnd);
			if (fwd.sqrMagnitude < 0.0001f) fwd = Vector3.forward;

			g.BowlerEnd = bowlEnd;
			g.BatsmanEnd = batEnd;
			g.Length = Mathf.Max(1f, fwd.magnitude);
			g.Forward = fwd.normalized;
			g.Right = Vector3.Cross(Vector3.up, g.Forward).normalized;
			g.GroundY = groundY;
			g.Unit = g.Length / RegulationPitchLength;
			g.IsValid = haveBat;
			return g;
		}

		/// <summary>Signed lateral offset of a point from the stumps line (+ = bowler's right).</summary>
		public float Lateral(Vector3 worldPoint)
		{
			return Vector3.Dot(worldPoint - BowlerEnd, Right);
		}

		/// <summary>Distance of a point along the pitch from the bowler-end stumps.</summary>
		public float Along(Vector3 worldPoint)
		{
			return Vector3.Dot(worldPoint - BowlerEnd, Forward);
		}

		public Vector3 OnGround(Vector3 p)
		{
			p.y = GroundY;
			return p;
		}

		public static Vector3 Flat(Vector3 v)
		{
			v.y = 0f;
			return v;
		}

		public static float FlatDistance(Vector3 a, Vector3 b)
		{
			return Flat(a - b).magnitude;
		}
	}
}
