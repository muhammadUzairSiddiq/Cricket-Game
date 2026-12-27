using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.Rendering;

namespace CricketGame.Gameplay
{
	/// <summary>
	/// Runs the new ground (prefab made by StadiumV2Installer): day and night light, pitch look, grass blades near the camera,
	/// the crowd's mood and boundary wave, and the wickets, which light up only when they are broken.
	/// Light values come from Tools/Blender/out/stadium/light.json.
	/// </summary>
	[DefaultExecutionOrder(-45)]
	public class StadiumDirector : MonoBehaviour
	{
		public static StadiumDirector Instance { get; private set; }

		public GameObject grass, wickets;
		public Material blades, wicket, skyDay, skyNight, glow;
		public Material[] pitches; // in the order of PitchType

		private static readonly int WorldToLocal = Shader.PropertyToID("_StadiumWorldToLocal"), Night = Shader.PropertyToID("_StadiumNight"),
			Mood = Shader.PropertyToID("_CrowdMood"), Wave = Shader.PropertyToID("_CrowdWave"), CrowdTime = Shader.PropertyToID("_CrowdTime"), Lit = Shader.PropertyToID("_Lit");

		private static readonly Vector3[] TowerAt = { new Vector3(84.2f, 44.2f, -56.8f), new Vector3(-79f, 44.2f, -84.4f), new Vector3(-72.2f, 44.2f, 95.7f), new Vector3(76.6f, 44.2f, 90.3f) };
		private static readonly Vector3[] TowerAim = { new Vector3(10.3f, 0f, -7f), new Vector3(-9.7f, 0f, -10.3f), new Vector3(-8.8f, 0f, 11.7f), new Vector3(9.4f, 0f, 11f) };
		private static readonly float[] TowerPower = { 1.607f, 1.297f, 1.219f, 1.245f };

		private readonly List<Light> towers = new List<Light>();
		private readonly List<Transform> cards = new List<Transform>();
		private readonly List<Renderer> pitchParts = new List<Renderer>();
		private readonly Dictionary<WicketBreakingSystem, List<Renderer>> lamps = new Dictionary<WicketBreakingSystem, List<Renderer>>();
		private readonly Dictionary<WicketBreakingSystem, float> brokenAt = new Dictionary<WicketBreakingSystem, float>();
		private MaterialPropertyBlock block;
		private Material skyInstance;
		private float mood, moodTarget = 0.1f;
		public bool IsNight { get; private set; }
		/// <summary>Set to draw grass for another camera than the main one.</summary>
		[System.NonSerialized] public Camera View;

		private void Awake()
		{
			Instance = this;
			block = new MaterialPropertyBlock();
			Shader.SetGlobalVector(Wave, new Vector4(0f, 0f, 0f, -1000f));
			foreach (var r in GetComponentsInChildren<Renderer>(true))
				if (r.name.StartsWith("Pitch")) pitchParts.Add(r);
			BuildTowers();
			LoadGrass();
			gameObject.AddComponent<StadiumScreen>();
		}

		private void OnEnable() { BowlerEvents.OnWicketBroken += Broken; }
		private void OnDisable() { BowlerEvents.OnWicketBroken -= Broken; }
		private void OnDestroy() { if (Instance == this) Instance = null; if (skyInstance != null) Destroy(skyInstance); }

		private void Start() { DressWickets(); }

		// ------------------------------------------------------------------ light

		private void BuildTowers()
		{
			for (int i = 0; i < 4; i++)
			{
				var go = new GameObject("Tower Light " + i);
				go.transform.SetParent(transform, false);
				go.transform.localPosition = TowerAt[i];
				go.transform.localRotation = Quaternion.LookRotation(TowerAim[i] - TowerAt[i]);
				var l = go.AddComponent<Light>();
				l.type = LightType.Directional;
				l.color = new Color(0.9f, 0.955f, 1f).gamma;
				l.intensity = TowerPower[i];
				l.shadows = LightShadows.None;
				l.enabled = false;
				towers.Add(l);
				Card(TowerAt[i], 60f, new Color(0.62f, 0.78f, 1f) * 0.38f);
				Card(TowerAt[i], 18f, new Color(0.95f, 0.98f, 1f) * 1.6f);
			}
		}

		private void Card(Vector3 at, float size, Color color)
		{
			if (glow == null) return;
			var go = GameObject.CreatePrimitive(PrimitiveType.Quad);
			Destroy(go.GetComponent<Collider>());
			go.name = "Glow";
			go.transform.SetParent(transform, false);
			go.transform.localPosition = at;
			go.transform.localScale = Vector3.one * size;
			var m = new Material(glow);
			m.SetColor("_Color", color);
			var r = go.GetComponent<MeshRenderer>();
			r.sharedMaterial = m; r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false;
			go.SetActive(false);
			cards.Add(go.transform);
		}

		/// <summary>Sets sky, sun or towers, and ambient. Returns the exposure for the camera grade.</summary>
		public float ApplyLight(Light sun, WeatherType weather)
		{
			IsNight = weather == WeatherType.Night;
			Shader.SetGlobalFloat(Night, IsNight ? 1f : 0f);
			foreach (var c in cards) c.gameObject.SetActive(IsNight);
			for (int i = 0; i < towers.Count; i++) towers[i].enabled = IsNight && i > 0; // the game's main light plays tower 0
			if (skyInstance != null) Destroy(skyInstance);
			skyInstance = new Material(IsNight ? skyNight : skyDay);
			if (!IsNight) skyInstance.SetFloat("_Rotation", Mathf.Repeat(skyDay.GetFloat("_Rotation") - transform.eulerAngles.y, 360f));
			RenderSettings.skybox = skyInstance;
			RenderSettings.fog = false;
			RenderSettings.ambientMode = AmbientMode.Trilight;
			RenderSettings.defaultReflectionMode = DefaultReflectionMode.Skybox;
			bool grey = weather == WeatherType.Overcast;
			if (IsNight)
			{
				// light thrown back by the lit grass, seats and stands
				RenderSettings.ambientSkyColor = new Color(0.045f, 0.055f, 0.085f).gamma;
				RenderSettings.ambientEquatorColor = new Color(0.10f, 0.11f, 0.11f).gamma;
				RenderSettings.ambientGroundColor = new Color(0.07f, 0.10f, 0.045f).gamma;
				RenderSettings.reflectionIntensity = 0.6f;
			}
			else
			{
				RenderSettings.ambientSkyColor = (grey ? new Color(0.50f, 0.53f, 0.58f) : new Color(0.36f, 0.44f, 0.63f)).gamma;
				RenderSettings.ambientEquatorColor = (grey ? new Color(0.36f, 0.38f, 0.38f) : new Color(0.35f, 0.36f, 0.35f)).gamma;
				RenderSettings.ambientGroundColor = new Color(0.18f, 0.21f, 0.11f).gamma;
				RenderSettings.reflectionIntensity = 0.8f;
			}
			if (sun != null)
			{
				Vector3 dir = IsNight ? TowerAim[0] - TowerAt[0] : new Vector3(0.6927f, -0.6200f, 0.3683f);
				sun.transform.rotation = Quaternion.LookRotation(transform.TransformDirection(dir), Vector3.up);
				sun.useColorTemperature = false;
				sun.color = (IsNight ? new Color(0.9f, 0.955f, 1f) : new Color(1f, 0.905f, 0.755f)).gamma;
				sun.intensity = IsNight ? TowerPower[0] : grey ? 0.75f : 1.98f;
				sun.shadows = LightShadows.Soft;
				sun.shadowStrength = IsNight ? 0.75f : grey ? 0.4f : 1f;
				sun.shadowBias = 0.04f; sun.shadowNormalBias = 0.3f;
				RenderSettings.sun = sun;
			}
			DynamicGI.UpdateEnvironment();
			return IsNight ? 0.05f : 0.8f;
		}

		public void ApplyPitch(PitchType type)
		{
			int i = Mathf.Clamp((int)type, 0, pitches.Length - 1);
			foreach (var r in pitchParts) if (r != null && r.name == "Pitch") r.sharedMaterial = pitches[i];
		}

		// ------------------------------------------------------------------ crowd

		/// <summary>The crowd gets up, first where the ball went, then round the ground.</summary>
		public static void Celebrate(Vector3 where, float strength = 1f)
		{
			if (Instance == null) return;
			Vector3 p = Instance.transform.InverseTransformPoint(where);
			Shader.SetGlobalVector(Wave, new Vector4(p.x, p.z, 0f, Time.time));
			Instance.mood = Mathf.Max(Instance.mood, strength);
		}

		public static void Tension(float v) { if (Instance != null) Instance.moodTarget = Mathf.Clamp01(v); }

		// ------------------------------------------------------------------ wickets

		private void DressWickets()
		{
			if (wickets == null) return;
			foreach (var system in FindObjectsByType<WicketBreakingSystem>())
			{
				var old = system.GetComponentsInChildren<MeshRenderer>().Where(r => r.enabled).ToList();
				var made = Dress(old, system.name);
				if (made != null) lamps[system] = made;
			}
			// the bowler's end has no breaking system, only a model
			var spare = FindObjectsByType<MeshRenderer>().Where(r => r.enabled && !r.transform.IsChildOf(transform) && r.sharedMaterial != wicket && NearBowlerEnd(r)).ToList();
			if (spare.Count > 0) StandNew("Wicket_South_", -10.06f, spare);
		}

		/// <summary>Stands a whole new wicket at one end and hides the old model there.</summary>
		private void StandNew(string prefix, float along, List<MeshRenderer> old)
		{
			var parts = wickets.GetComponentsInChildren<MeshFilter>(true).Where(f => f.name.StartsWith(prefix) && f.name.EndsWith("_LOD0")).ToList();
			var stump = parts.Find(f => f.name.Contains("Stump_L"));
			var bail = parts.Find(f => f.name.Contains("Bail_L"));
			if (stump == null || bail == null) return;
			var root = new GameObject("Bowler End Wicket").transform;
			root.SetParent(transform, false);
			float top = 0.71f; // set by the first stump: the bails lie on it
			for (int i = 0; i < 5; i++)
			{
				bool isStump = i < 3;
				var src = isStump ? stump : bail;
				var go = new GameObject(isStump ? "Stump" : "Bail");
				go.AddComponent<MeshFilter>().sharedMesh = src.sharedMesh;
				var r = go.AddComponent<MeshRenderer>();
				r.sharedMaterial = wicket;
				go.transform.SetParent(root, false);
				go.transform.localRotation = Quaternion.Inverse(wickets.transform.rotation) * src.transform.rotation;
				go.transform.localScale = src.transform.lossyScale;
				Vector3 at = transform.InverseTransformPoint(r.bounds.center);
				float half = r.bounds.extents.y / transform.lossyScale.y;
				if (isStump) top = half * 2f + 0.004f;
				go.transform.localPosition += isStump ? new Vector3((i - 1) * 0.095f, half, along) - at : new Vector3((i - 3.5f) * 0.11f, top, along) - at;
			}
			foreach (var r in old) r.enabled = false;
		}

		private bool NearBowlerEnd(MeshRenderer r)
		{
			Vector3 p = transform.InverseTransformPoint(r.bounds.center);
			return Mathf.Abs(p.x) < 0.4f && Mathf.Abs(p.z + 10.06f) < 0.4f && p.y > 0.1f && p.y < 1f && r.bounds.size.y < 1.1f * transform.lossyScale.x;
		}

		private List<Renderer> Dress(List<MeshRenderer> old, string label)
		{
			if (old.Count < 3) { Debug.LogWarning("[Stadium] " + label + ": only " + old.Count + " wicket parts"); return null; }
			if (Debug.isDebugBuild) Debug.Log("[Stadium] " + label + ": " + string.Join(" | ", old.Select(r => r.name + " " + transform.InverseTransformPoint(r.bounds.center).ToString("F2") + " " + r.bounds.size.ToString("F2"))));
			// the nearer model set belongs to this end
			bool north = transform.InverseTransformPoint(old[0].bounds.center).z > 0f;
			string prefix = north ? "Wicket_North_" : "Wicket_South_";
			var parts = wickets.GetComponentsInChildren<MeshFilter>(true).Where(f => f.name.StartsWith(prefix) && f.name.EndsWith("_LOD0")).ToList();
			if (parts.Count != 5) { Debug.LogWarning("[Stadium] wicket model has " + parts.Count + " parts for " + prefix); return null; }
			var stumps = old.Where(r => r.bounds.size.y > r.bounds.size.x * 3f).OrderBy(r => transform.InverseTransformPoint(r.bounds.center).x).ToList();
			var bails = old.Except(stumps).Where(r => r.bounds.size.y < 0.1f * transform.lossyScale.x).OrderBy(r => transform.InverseTransformPoint(r.bounds.center).x).ToList();
			if (stumps.Count != 3) { Debug.LogWarning("[Stadium] " + label + ": " + stumps.Count + " stumps, " + bails.Count + " bails"); return null; }
			var made = new List<Renderer>();
			Swap(stumps, parts.Where(p => p.name.Contains("Stump")), made, true);
			Swap(bails, parts.Where(p => p.name.Contains("Bail")), made, false);
			foreach (var r in old) r.enabled = false;
			return made;
		}

		private void Swap(List<MeshRenderer> old, IEnumerable<MeshFilter> parts, List<Renderer> made, bool stand)
		{
			Vector3 Centre(MeshFilter f) => wickets.transform.worldToLocalMatrix.MultiplyPoint3x4(f.transform.TransformPoint(f.sharedMesh.bounds.center));
			var fresh = parts.OrderBy(p => Centre(p).x).ToList();
			if (stand) for (int i = 0; i < fresh.Count; i++) if (fresh[i].name.Contains("_M_")) fresh[i] = fresh[0]; // the middle one is the same stump; its exported mesh has stray points
			for (int i = 0; i < Mathf.Min(old.Count, fresh.Count); i++)
			{
				var go = new GameObject(fresh[i].name);
				go.AddComponent<MeshFilter>().sharedMesh = fresh[i].sharedMesh;
				var r = go.AddComponent<MeshRenderer>();
				r.sharedMaterial = wicket;
				var t = go.transform;
				t.rotation = transform.rotation * (Quaternion.Inverse(wickets.transform.rotation) * fresh[i].transform.rotation);
				t.localScale = Vector3.Scale(fresh[i].transform.lossyScale, transform.lossyScale);
				Bounds a = old[i].bounds, b = r.bounds;
				Vector3 move = a.center - b.center;
				if (stand) move.y = a.min.y - b.min.y; // stands where the old one stood
				t.position += move;
				t.SetParent(old[i].transform, true);
				made.Add(r);
			}
		}

		private void Broken(WicketBreakingSystem w)
		{
			brokenAt[w] = Time.time;
			Celebrate(w.transform.position);
		}

		private void UpdateLamps()
		{
			if (brokenAt.Count == 0) return;
			WicketBreakingSystem done = null;
			foreach (var kv in brokenAt)
			{
				float age = Time.time - kv.Value;
				bool over = kv.Key == null || age > kv.Key.StumpLifetime;
				float k = over ? 0f : age < 0.25f ? (Mathf.Repeat(age, 0.08f) < 0.05f ? 1.4f : 0.2f) : 1f;
				if (kv.Key != null && lamps.TryGetValue(kv.Key, out var rs))
				{
					block.SetFloat(Lit, k);
					foreach (var r in rs) if (r != null) { if (over) r.SetPropertyBlock(null); else r.SetPropertyBlock(block); }
				}
				if (over) done = kv.Key;
			}
			if (!ReferenceEquals(done, null)) brokenAt.Remove(done);
		}

		// ------------------------------------------------------------------ grass

		private readonly Mesh[,] tufts = new Mesh[4, 3]; // shape A-D, Mid / Normal / Far
		private readonly Matrix4x4[] tuftTurn = new Matrix4x4[12];
		private readonly List<Matrix4x4>[] batch = new List<Matrix4x4>[12];
		private bool hasGrass;

		private void LoadGrass()
		{
			if (grass == null) return;
			string[] lod = { "_Mid", "_Normal", "_Far" };
			foreach (var f in grass.GetComponentsInChildren<MeshFilter>(true))
				for (int s = 0; s < 4; s++)
				for (int l = 0; l < 3; l++)
					if (f.name == "Grass_Patch_" + (char)('A' + s) + lod[l])
					{
						tufts[s, l] = f.sharedMesh;
						var m = grass.transform.worldToLocalMatrix * f.transform.localToWorldMatrix;
						m.SetColumn(3, new Vector4(0f, 0f, 0f, 1f));
						Vector3 mid = m.MultiplyPoint3x4(f.sharedMesh.bounds.center);
						m = Matrix4x4.Translate(new Vector3(-mid.x, 0f, -mid.z)) * m; // turn each patch about its middle
						tuftTurn[s * 3 + l] = m;
					}
			hasGrass = tufts[0, 1] != null && tufts[0, 2] != null && blades != null;
			for (int i = 0; i < batch.Length; i++) batch[i] = new List<Matrix4x4>(512);
		}

		private void DrawGrass(Camera cam)
		{
			if (!hasGrass || cam == null || SystemInfo.systemMemorySize < 3200) return;
			Vector3 eye = transform.InverseTransformPoint(cam.transform.position);
			if (eye.y > 9f) return; // blades are smaller than a pixel from up there
			bool high = !Application.isMobilePlatform || SystemInfo.systemMemorySize > 7000;
			float mid = high ? 6.5f : 0f, normal = high ? 13f : 11.5f, far = high ? 22f : 17f;
			Vector3 look = transform.InverseTransformDirection(cam.transform.forward);
			foreach (var b in batch) b.Clear();
			var world = transform.localToWorldMatrix;
			int r = Mathf.CeilToInt(far), cx = Mathf.FloorToInt(eye.x), cz = Mathf.FloorToInt(eye.z);
			for (int z = cz - r; z <= cz + r; z++)
			for (int x = cx - r; x <= cx + r; x++)
			{
				float px = x + 0.5f, pz = z + 0.5f;
				if (Mathf.Abs(px) < 1.4f && Mathf.Abs(pz) < 11.5f) continue;
				float dx = px - eye.x, dz = pz - eye.z, d = Mathf.Sqrt(dx * dx + dz * dz);
				if (d > far || (d > 2.5f && dx * look.x + dz * look.z < 0f && look.y > -0.6f)) continue;
				int hash = (x * 73856093) ^ (z * 19349663), shape = (hash >> 3) & 3, turn = (hash >> 7) & 3;
				int lod = d < mid ? 0 : d < normal ? 1 : 2;
				float h = Mathf.Lerp(1f, 0.15f, Mathf.InverseLerp(far * 0.55f, far, d));
				var m = world * Matrix4x4.TRS(new Vector3(px, 0f, pz), Quaternion.Euler(0f, turn * 90f, 0f), new Vector3(1f, h, 1f)) * tuftTurn[shape * 3 + lod];
				batch[shape * 3 + lod].Add(m);
			}
			var rp = new RenderParams(blades) { shadowCastingMode = ShadowCastingMode.Off, receiveShadows = true, camera = cam,
				worldBounds = new Bounds(cam.transform.position, Vector3.one * far * 3f * transform.lossyScale.x) };
			for (int i = 0; i < batch.Length; i++)
			{
				var mesh = tufts[i / 3, i % 3];
				if (mesh == null) continue;
				for (int from = 0; from < batch[i].Count; from += 500)
					UnityEngine.Graphics.RenderMeshInstanced(rp, mesh, 0, batch[i], Mathf.Min(500, batch[i].Count - from), from);
			}
		}

		// ------------------------------------------------------------------ every frame

		private void LateUpdate()
		{
			Shader.SetGlobalMatrix(WorldToLocal, transform.worldToLocalMatrix);
			Shader.SetGlobalFloat(CrowdTime, Time.time);
			mood = Mathf.MoveTowards(mood, moodTarget, Time.deltaTime * 0.12f);
			Shader.SetGlobalFloat(Mood, mood);
			UpdateLamps();
			var cam = View != null ? View : Camera.main;
			if (cam == null) foreach (var c in Camera.allCameras) if (c.targetTexture == null) { cam = c; break; }
			DrawGrass(cam);
			if (!IsNight || cam == null) return;
			foreach (var c in cards) c.rotation = cam.transform.rotation;
		}
	}
}
