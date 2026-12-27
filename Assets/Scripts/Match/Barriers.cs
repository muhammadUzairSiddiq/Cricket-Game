using System.Collections.Generic;
using UnityEngine;

namespace CricketGame.Match
{
	/// <summary>
	/// Obstacles for the six-hitting tasks. The ball path is tested against them point by point at contact,
	/// so a fast ball can never slip through a thin wall.
	/// </summary>
	public class BarrierField : MonoBehaviour
	{
		private struct Ring { public float Angle, Height, Radius; }

		private MatchConfig config;
		private Ground ground;
		private float height;
		private readonly List<GameObject> built = new List<GameObject>();
		private readonly List<Ring> rings = new List<Ring>();
		private Transform gate;
		private const float GateHalf = 13f, ArcHalf = 78f;
		private const float ZoneHalf = 21f;
		private static readonly float[] Zones = { -58f, 8f, 66f };
		private float roofAngle;

		public string Hint { get; private set; } = "";

		public void Setup(MatchConfig c, Ground g)
		{
			config = c; ground = g; height = c.BarrierHeight;
			Rebuild();
		}

		public void Clear()
		{
			foreach (var go in built) if (go != null) Destroy(go);
			built.Clear(); rings.Clear(); gate = null;
		}

		/// <summary>After each ball: the combo wall grows on a clean hit, the roof target moves.</summary>
		public void NextBall(bool clean)
		{
			if (config == null) return;
			if (config.Barrier == BarrierType.ComboWall) { height = clean ? height + 1.6f : config.BarrierHeight; Rebuild(); }
			else if (config.Barrier == BarrierType.RoofTarget) Rebuild();
		}

		private void Rebuild()
		{
			Clear();
			float r = config.BarrierDistance;
			switch (config.Barrier)
			{
				case BarrierType.Wall:
				case BarrierType.ComboWall:
					Wall(-ArcHalf, ArcHalf, r, 0f, height, new Color(0.95f, 0.35f, 0.2f, 0.55f), transform);
					Wall(-ArcHalf, ArcHalf, r, height - 0.35f, height, new Color(1f, 0.85f, 0.25f, 0.95f), transform);
					Hint = $"WALL {height:0.#} m HIGH";
					break;
				case BarrierType.MovingGate:
					gate = new GameObject("Moving gate").transform;
					gate.SetParent(transform, false);
					built.Add(gate.gameObject);
					Wall(-170f, -GateHalf, r, 0f, height, new Color(0.95f, 0.35f, 0.2f, 0.5f), gate);
					Wall(GateHalf, 170f, r, 0f, height, new Color(0.95f, 0.35f, 0.2f, 0.5f), gate);
					Hint = "HIT THROUGH THE GAP";
					break;
				case BarrierType.NoFlyZone:
					foreach (float z in Zones) Wall(z - ZoneHalf, z + ZoneHalf, r, 0f, height, new Color(1f, 0.15f, 0.2f, 0.28f), transform);
					Hint = "AVOID THE RED ZONES";
					break;
				case BarrierType.Rings:
					float[] angles = { -46f, -14f, 14f, 46f };
					for (int i = 0; i < angles.Length; i++)
					{
						var ring = new Ring { Angle = angles[i], Height = config.BarrierHeight + (i % 2) * 3.5f, Radius = 4.6f };
						rings.Add(ring);
						BuildRing(ring, r);
					}
					Hint = "THROUGH ANY RING";
					break;
				case BarrierType.RoofTarget:
					roofAngle = Random.Range(-48f, 48f);
					Wall(roofAngle - 16f, roofAngle + 16f, 71f, 0f, 14f, new Color(1f, 0.8f, 0.2f, 0.45f), transform);
					Hint = "HIT THE GOLD ZONE FOR SIX";
					break;
			}
		}

		/// <summary>What a hit in this direction meets right now: 1 target, -1 blocked, 0 does not count.</summary>
		public int StateAt(float angle)
		{
			if (config == null || ground == null) return 0;
			switch (config.Barrier)
			{
				case BarrierType.Wall:
				case BarrierType.ComboWall: return Mathf.Abs(angle) <= ArcHalf ? 1 : 0;
				case BarrierType.MovingGate: return Mathf.Abs(Mathf.DeltaAngle(GateAngleAsOff(Time.time), angle)) <= GateHalf ? 1 : -1;
				case BarrierType.NoFlyZone:
					foreach (float z in Zones) if (Mathf.Abs(Mathf.DeltaAngle(z, angle)) <= ZoneHalf) return -1;
					return 1;
				case BarrierType.Rings:
					foreach (var ring in rings) if (Mathf.Abs(Mathf.DeltaAngle(ring.Angle, angle)) * Mathf.Deg2Rad * config.BarrierDistance <= ring.Radius) return 1;
					return 0;
				default: return Mathf.Abs(Mathf.DeltaAngle(roofAngle, angle)) <= 16f ? 1 : 0;
			}
		}

		private float GateAngle(float time) { return Mathf.Sin(time * 0.9f) * 42f; }

		private void Update()
		{
			if (gate == null || ground == null) return;
			gate.SetPositionAndRotation(ground.Striker, Quaternion.AngleAxis(GateAngle(Time.time), Vector3.up));
		}

		/// <summary>Judges the shot and stops the ball at a barrier it runs into.</summary>
		public void Judge(BallPath path, PlayOutcome o, float now)
		{
			float r = config.BarrierDistance;
			for (int i = 1; i < path.Points.Count; i++)
			{
				Vector3 a = path.Points[i - 1], b = path.Points[i];
				float ra = FieldSim.Flat(a - ground.Striker), rb = FieldSim.Flat(b - ground.Striker);
				if (ra < r && rb >= r)
				{
					Vector3 x = Vector3.Lerp(a, b, Mathf.InverseLerp(ra, rb, r));
					float ang = ground.AngleOf(x, false), h = x.y - ground.Y;
					switch (config.Barrier)
					{
						case BarrierType.Wall:
						case BarrierType.ComboWall:
							if (Mathf.Abs(ang) <= ArcHalf)
							{
								if (h <= height + 0.1f) { Stop(path, o, i, "HIT THE WALL"); return; }
								o.BarrierClean = i < path.FirstBounce; o.BarrierText = "CLEARED IT!";
							}
							else o.BarrierText = "WRONG DIRECTION";
							return;
						case BarrierType.MovingGate:
							// the mesh turns clockwise seen from above; ang is off-side positive for a right-hander
							float off = Mathf.DeltaAngle(GateAngleAsOff(now + path.Time(i)), ang);
							if (h > height) { o.BarrierText = "OVER THE TOP"; return; }
							if (Mathf.Abs(off) > GateHalf - 0.3f) { Stop(path, o, i, "HIT THE BARRIER"); return; }
							o.BarrierClean = true; o.BarrierText = "THROUGH THE GAP!";
							return;
						case BarrierType.NoFlyZone:
							foreach (float z in Zones)
								if (Mathf.Abs(Mathf.DeltaAngle(z, ang)) <= ZoneHalf) { Stop(path, o, i, "NO-FLY ZONE"); return; }
							o.BarrierClean = o.Six; o.BarrierText = o.Six ? "CLEAN SIX!" : "NEEDS TO BE A SIX";
							return;
						case BarrierType.Rings:
							foreach (var ring in rings)
							{
								float side = Mathf.DeltaAngle(ring.Angle, ang) * Mathf.Deg2Rad * r;
								float up = h - ring.Height;
								if (side * side + up * up <= ring.Radius * ring.Radius) { o.BarrierClean = true; o.BarrierText = "THROUGH THE RING!"; return; }
							}
							o.BarrierText = "MISSED THE RINGS";
							return;
					}
				}
			}
			if (config.Barrier == BarrierType.RoofTarget)
			{
				float ang = ground.AngleOf(o.FieldPoint, false);
				o.BarrierClean = o.Six && Mathf.Abs(Mathf.DeltaAngle(roofAngle, ang)) <= 16f;
				o.BarrierText = o.BarrierClean ? "GOLD ZONE!" : o.Six ? "SIX, WRONG SPOT" : "NOT FAR ENOUGH";
			}
			else o.BarrierText = "DIDN'T REACH";
		}

		private float GateAngleAsOff(float time)
		{
			Vector3 d = Quaternion.AngleAxis(GateAngle(time), Vector3.up) * -ground.Forward;
			return ground.AngleOf(ground.Striker + d * 10f, false);
		}

		private static void Stop(BallPath path, PlayOutcome o, int i, string text)
		{
			o.BarrierHit = true; o.BarrierClean = false; o.BarrierText = text;
			o.Six = o.Four = o.Caught = false; o.Runs = 0;
			o.FieldPoint = path.Points[i]; o.FieldTime = path.Time(i);
			// drop to the ground from the point of impact
			Vector3 p = path.Points[i - 1];
			path.CutAt(i - 1);
			float v = 0f, y0 = 0.65f;
			for (int k = 0; k < 60 && p.y > y0; k++) { v += 9.81f * BallPath.Dt; p.y = Mathf.Max(y0, p.y - v * BallPath.Dt); path.Points.Add(p); }
			o.EndTime = path.Duration + 0.6f;
		}

		// ------------------------------------------------------------------ meshes
		private void Wall(float from, float to, float r, float y0, float y1, Color color, Transform parent)
		{
			int n = Mathf.Max(2, Mathf.CeilToInt((to - from) / 4f));
			var v = new Vector3[(n + 1) * 2];
			var t = new int[n * 12];
			bool local = parent != transform;
			for (int i = 0; i <= n; i++)
			{
				Vector3 d = ground.Direction(Mathf.Lerp(from, to, (float)i / n), false) * r;
				if (!local) d += ground.Striker;
				float gy = local ? 0f : ground.Y - ground.Striker.y;
				v[i * 2] = d + Vector3.up * (gy + y0);
				v[i * 2 + 1] = d + Vector3.up * (gy + y1);
			}
			for (int i = 0, k = 0; i < n; i++)
			{
				int a = i * 2, b = a + 1, c = a + 2, e = a + 3;
				t[k++] = a; t[k++] = b; t[k++] = c; t[k++] = c; t[k++] = b; t[k++] = e;
				t[k++] = a; t[k++] = c; t[k++] = b; t[k++] = c; t[k++] = e; t[k++] = b;
			}
			var m = new Mesh { name = "Barrier" };
			m.vertices = v; m.triangles = t; m.RecalculateBounds();
			Spawn("Barrier wall", m, color, parent);
		}

		private void BuildRing(Ring ring, float r)
		{
			Vector3 dir = ground.Direction(ring.Angle, false);
			Vector3 c = ground.Striker + dir * r; c.y = ground.Y + ring.Height;
			Vector3 side = Vector3.Cross(Vector3.up, dir).normalized;
			const int seg = 40; const float tube = 0.32f;
			var v = new Vector3[seg * 4]; var t = new int[seg * 24];
			for (int i = 0; i < seg; i++)
			{
				float a = i * Mathf.PI * 2f / seg;
				Vector3 o = side * Mathf.Cos(a) + Vector3.up * Mathf.Sin(a);
				v[i * 4] = c + o * (ring.Radius + tube); v[i * 4 + 1] = c + o * ring.Radius + dir * tube;
				v[i * 4 + 2] = c + o * (ring.Radius - tube); v[i * 4 + 3] = c + o * ring.Radius - dir * tube;
			}
			int k = 0;
			for (int i = 0; i < seg; i++)
				for (int j = 0; j < 4; j++)
				{
					int a = i * 4 + j, b = i * 4 + (j + 1) % 4, d = ((i + 1) % seg) * 4 + j, e = ((i + 1) % seg) * 4 + (j + 1) % 4;
					t[k++] = a; t[k++] = b; t[k++] = d; t[k++] = d; t[k++] = b; t[k++] = e;
				}
			var m = new Mesh { name = "Ring" };
			m.vertices = v; m.triangles = t; m.RecalculateBounds();
			Spawn("Ring", m, new Color(1f, 0.8f, 0.15f, 1f), transform);
			Wall(ring.Angle - 0.35f, ring.Angle + 0.35f, r, 0f, ring.Height - ring.Radius, new Color(0.9f, 0.9f, 0.95f, 1f), transform);
		}

		private void Spawn(string name, Mesh m, Color color, Transform parent)
		{
			var go = new GameObject(name);
			go.transform.SetParent(parent, false);
			go.AddComponent<MeshFilter>().sharedMesh = m;
			var mr = go.AddComponent<MeshRenderer>();
			mr.sharedMaterial = RuntimeMaterials.Unlit(color);
			mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
			if (parent == transform) built.Add(go);
		}
	}

	/// <summary>Materials made in code. URP Lit is used by scene materials, so it is in every build.</summary>
	public static class RuntimeMaterials
	{
		private static readonly Dictionary<Color, Material> unlit = new Dictionary<Color, Material>();
		private static readonly Dictionary<Color, Material> lit = new Dictionary<Color, Material>();

		public static Material Unlit(Color c)
		{
			if (unlit.TryGetValue(c, out var m) && m != null) return m;
			// Sprites/Default is always included in builds, blends with alpha and is double-sided
			m = new Material(Shader.Find("Sprites/Default")) { name = "Unlit (runtime)", color = c };
			m.renderQueue = 3000;
			unlit[c] = m;
			return m;
		}

		/// <summary>URP Lit copied from a material that ships with the game.</summary>
		public static Material Lit(Color c, float smoothness = 0.3f)
		{
			if (lit.TryGetValue(c, out var m) && m != null) return m;
			Shader s = Shader.Find("Universal Render Pipeline/Lit");
			m = new Material(s != null ? s : Shader.Find("Sprites/Default")) { name = "Lit (runtime)", color = c };
			if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", c);
			if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", smoothness);
			lit[c] = m;
			return m;
		}
	}
}
