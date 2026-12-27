using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using CricketGame.Gameplay;
using Object = UnityEngine.Object;

namespace CricketGame.EditorTools
{
	/// <summary>
	/// Brings Tools/Blender/out/stadium into the project: copies files, sets import options, builds the eight materials,
	/// the prefab Resources/StadiumV2/Stadium and places it in the open scene. Run "Cricket Game > Environment > Install Stadium V2".
	/// </summary>
	public class StadiumV2Installer : AssetPostprocessor
	{
		private const string Source = "Tools/Blender/out/stadium";
		private const string Root = "Assets/Environment/StadiumV2/";
		private const string Prefab = "Assets/Resources/StadiumV2/Stadium.prefab";
		public const string SceneName = "Stadium V2";

		private void OnPreprocessTexture()
		{
			if (!assetPath.StartsWith(Root)) return;
			var ti = (TextureImporter)assetImporter;
			string n = Path.GetFileNameWithoutExtension(assetPath);
			bool data = n.EndsWith("_n") || n.EndsWith("_mask") || n.EndsWith("_m");
			ti.sRGBTexture = !data;
			ti.mipmapEnabled = true;
			ti.anisoLevel = n.StartsWith("sg_pitch") || n.StartsWith("sg_ground") || n.StartsWith("sg_grass") ? 6 : 2;
			ti.wrapMode = n == "sg_ground" || n == "sg_crowd" || (n.StartsWith("sg_pitch_") && n != "sg_pitch_detail") ? TextureWrapMode.Clamp : TextureWrapMode.Repeat;
			if (n == "sg_crowd" || n == "sg_cutout") { ti.mipMapsPreserveCoverage = true; ti.alphaTestReferenceValue = 0.4f; }
			ti.maxTextureSize = n == "sg_crowd" || n.StartsWith("sg_pitch_") && n != "sg_pitch_detail" || n == "sg_trim_color" ? 2048 : 1024;
			foreach (var p in new[] { "Android", "iPhone" })
			{
				var s = ti.GetPlatformTextureSettings(p);
				s.overridden = true; s.maxTextureSize = ti.maxTextureSize;
				s.format = n.StartsWith("sg_pitch") || n.StartsWith("sg_trim") ? TextureImporterFormat.ASTC_6x6 : TextureImporterFormat.ASTC_8x8;
				ti.SetPlatformTextureSettings(s);
			}
		}

		private void OnPreprocessModel()
		{
			if (!assetPath.StartsWith(Root)) return;
			var mi = (ModelImporter)assetImporter;
			mi.importAnimation = mi.importCameras = mi.importLights = false;
			mi.animationType = ModelImporterAnimationType.None;
			mi.importNormals = ModelImporterNormals.Import;
			mi.importTangents = assetPath.Contains("Pitch") ? ModelImporterTangents.CalculateMikk : ModelImporterTangents.None;
			mi.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
			mi.isReadable = false;
			mi.bakeAxisConversion = true;
		}

		[MenuItem("Cricket Game/Environment/Install Stadium V2")]
		public static void Install()
		{
			foreach (var sub in new[] { "", "Textures" })
			{
				Directory.CreateDirectory(Root + sub);
				foreach (var f in Directory.GetFiles(Path.Combine(Source, sub)))
				{
					string ext = Path.GetExtension(f);
					if (ext != ".fbx" && ext != ".png" && ext != ".hdr") continue;
					string to = Root + (sub == "" ? "" : sub + "/") + Path.GetFileName(f);
					if (!File.Exists(to) || new FileInfo(to).Length != new FileInfo(f).Length || File.GetLastWriteTimeUtc(to) < File.GetLastWriteTimeUtc(f)) File.Copy(f, to, true);
				}
			}
			AssetDatabase.Refresh();
			var mats = Materials();
			var root = new GameObject(SceneName);
			foreach (string path in Directory.GetFiles(Root, "*.fbx").Select(p => p.Replace('\\', '/')).OrderBy(p => p))
			{
				if (path.EndsWith("Grass.fbx") || path.EndsWith("Wickets.fbx")) continue; // drawn and replaced at run time
			var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(path), root.transform);
				go.transform.localRotation = Quaternion.Euler(0f, 180f, 0f); // the FBX axis change turns the ground round; light.json uses the original way
				Dress(go, mats);
			}
			var dir = root.AddComponent<StadiumDirector>();
			dir.grass = AssetDatabase.LoadAssetAtPath<GameObject>(Root + "Grass.fbx");
			dir.wickets = AssetDatabase.LoadAssetAtPath<GameObject>(Root + "Wickets.fbx");
			dir.blades = mats["SG_GrassBlades"]; dir.wicket = mats["SG_Wicket"];
			dir.pitches = new[] { mats["SG_Pitch"], mats["SG_Pitch_green"], mats["SG_Pitch_dusty"], mats["SG_Pitch_flat"] };
			dir.skyDay = mats["Sky_Day"]; dir.skyNight = mats["Sky_Night"];
			dir.glow = mats["Glow"];
			Directory.CreateDirectory(Path.GetDirectoryName(Prefab));
			PrefabUtility.SaveAsPrefabAsset(root, Prefab);
			Object.DestroyImmediate(root);
			Place();
			Debug.Log("[StadiumV2] installed");
		}

		/// <summary>For the command line: opens the game scene, installs the ground and imports the bowling actions.</summary>
		public static void InstallBatch()
		{
			EditorSceneManager.OpenScene("Assets/Scenes/Gameplay.unity");
			Install();
			BowlerClipImporter.Import();
			GearInstaller.Import();
			BatsmanImporter.ImportSet();
			PlayerBodyImporter.Import();
		}

		private static void Dress(GameObject go, Dictionary<string, Material> mats)
		{
			foreach (var r in go.GetComponentsInChildren<Renderer>(true))
			{
				r.sharedMaterials = r.sharedMaterials.Select(m =>
				{
					string n = m != null ? m.name.Split('.')[0].Split(' ')[0] : "";
					if (n.StartsWith("SG_Pitch")) n = "SG_Pitch";
					if (mats.TryGetValue(n, out var k)) return k;
					Debug.LogError("[StadiumV2] no material for " + n + " on " + r.name);
					return mats["SG_Trim"];
				}).ToArray();
				bool flat = r.name.StartsWith("Ground") || r.name.StartsWith("Pitch") || r.name.Contains("Crowd") || r.name.StartsWith("Town") || r.name.Contains("Rope") || r.name.StartsWith("Screens");
				r.shadowCastingMode = flat ? ShadowCastingMode.Off : ShadowCastingMode.On;
				r.lightProbeUsage = LightProbeUsage.Off;
				var flags = StaticEditorFlags.OccludeeStatic | StaticEditorFlags.BatchingStatic;
				if (r.name.Contains("Structure") || r.name.Contains("Roof") || r.name.StartsWith("Media")) flags |= StaticEditorFlags.OccluderStatic;
				GameObjectUtility.SetStaticEditorFlags(r.gameObject, flags);
			}
			foreach (var g in go.GetComponentsInChildren<LODGroup>(true))
			{
				var l = g.GetLODs();
				if (l.Length > 0) l[0].screenRelativeTransitionHeight = 0.16f;
				l[l.Length - 1].screenRelativeTransitionHeight = 0.002f;
				g.SetLODs(l);
			}
		}

		private static Dictionary<string, Material> Materials()
		{
			var shader = Shader.Find("Cricket/Stadium");
			var d = new Dictionary<string, Material>();
			Texture2D T(string n) => AssetDatabase.LoadAssetAtPath<Texture2D>(Root + "Textures/" + n);
			Material Make(string name, string part, int index, string baseMap, float smooth, float spec, bool twoSided = false)
			{
				Directory.CreateDirectory(Root + "Materials");
				string path = Root + "Materials/" + name + ".mat";
				var m = AssetDatabase.LoadAssetAtPath<Material>(path);
				if (m == null) { m = new Material(shader); AssetDatabase.CreateAsset(m, path); }
				m.shader = shader;
				m.shaderKeywords = new[] { "_PART_" + part };
				m.SetFloat("_PART", index);
				m.SetTexture("_BaseMap", T(baseMap));
				m.SetFloat("_Smoothness", smooth); m.SetFloat("_Specular", spec); m.SetFloat("_Cull", twoSided ? 0f : 2f);
				m.enableInstancing = part == "BLADES";
				// Unity has no AgX tone curve; these bring each surface to the colour of Previews/Stadium/approved
				m.SetVector("_Tint", part == "PITCH" ? new Vector4(1.46f, 1.36f, 1.6f, 1f) : part == "GROUND" || part == "BLADES" ? new Vector4(0.86f, 0.83f, 0.8f, 1f)
					: part == "CROWD" ? new Vector4(0.55f, 0.55f, 0.55f, 1f) : part == "CUTOUT" ? new Vector4(0.6f, 0.58f, 0.6f, 1f) : Vector4.one);
				m.renderQueue = part == "CUTOUT" || part == "CROWD" ? 2450 : -1;
				d[name] = m;
				EditorUtility.SetDirty(m);
				return m;
			}
			var trim = Make("SG_Trim", "TRIM", 0, "sg_trim_color.png", 0.3f, 0.3f);
			trim.SetTexture("_MaskMap", T("sg_trim_mask.png")); trim.SetTexture("_EmitMap", T("sg_trim_emit.png"));
			Make("SG_Cutout", "CUTOUT", 1, "sg_cutout.png", 0.3f, 0.3f, true);
			Make("SG_Ground", "GROUND", 2, "sg_ground.png", 0.05f, 0.12f).SetTexture("_DetailMap", T("sg_grass_detail.png"));
			foreach (var look in new[] { "standard", "green", "dusty", "flat" })
			{
				var p = Make(look == "standard" ? "SG_Pitch" : "SG_Pitch_" + look, "PITCH", 3, $"sg_pitch_{look}.png", 0.2f, 0.3f);
				p.SetTexture("_NormalMap", T($"sg_pitch_{look}_n.png")); p.SetTexture("_DetailMap", T("sg_pitch_detail.png"));
			}
			Make("SG_Screen", "SCREEN", 4, "sg_screen.png", 0.4f, 0.3f);
			Make("SG_Wicket", "WICKET", 5, "sg_wicket.png", 0.5f, 0.6f).SetTexture("_MaskMap", T("sg_wicket_m.png"));
			Make("SG_GrassBlades", "BLADES", 6, "sg_ground.png", 0.45f, 0.25f, true);
			Make("SG_Crowd", "CROWD", 7, "sg_crowd.png", 0f, 0f, true);

			Material Sky(string name, string sh, Action<Material> set)
			{
				string path = Root + "Materials/" + name + ".mat";
				var m = AssetDatabase.LoadAssetAtPath<Material>(path);
				if (m == null) { m = new Material(Shader.Find(sh)); AssetDatabase.CreateAsset(m, path); }
				set(m); d[name] = m; EditorUtility.SetDirty(m);
				return m;
			}
			Sky("Sky_Day", "Skybox/Panoramic", m =>
			{
				m.SetTexture("_MainTex", T("sky_day.hdr"));
				// column u of the panorama looks along angle (u - 0.75) * 360 clockwise from +z; turn it onto the sun
				float sun = Mathf.Atan2(-0.6133f, -0.3261f) * Mathf.Rad2Deg, column = (0.595f - 0.5f) * 360f;
				m.SetFloat("_Rotation", Mathf.Repeat(column - sun, 360f));
				m.SetFloat("_Exposure", 1f);
			});
			Sky("Sky_Night", "Cricket/NightSky", m => { });
			Sky("Glow", "Cricket/Glow", m => m.SetTexture("_MainTex", T("sg_glow.png")));
			AssetDatabase.SaveAssets();
			return d;
		}

		private static void Place()
		{
			var pitch = PitchGeometry.Resolve(Object.FindAnyObjectByType<BowlingController>());
			if (!pitch.IsValid) { Debug.LogError("[StadiumV2] no pitch in the open scene"); return; }
			var old = GameObject.Find(SceneName);
			if (old != null) Object.DestroyImmediate(old);
			// the two older grounds stay in the scene, switched off, and are left out of phone builds. Find() would skip them.
			GameObject hd = null;
			foreach (var t in Object.FindObjectsByType<Transform>(FindObjectsInactive.Include))
			{
				if (t.name == "Cricket Ground HD") hd = t.gameObject;
				else if (t.name != "karachi stadium" || t.gameObject.activeSelf) continue;
				t.gameObject.tag = "EditorOnly";
				Debug.Log("[StadiumV2] left out of builds: " + t.name);
			}
			if (hd != null)
			{
				var field = hd.transform.Find("Field Collider"); // the ball still needs a floor
				if (field != null) field.SetParent(hd.transform.parent, true);
				hd.SetActive(false);
			}
			var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(Prefab));
			go.name = SceneName;
			go.transform.SetPositionAndRotation(new Vector3(pitch.Middle.x, pitch.GroundY, pitch.Middle.z), Quaternion.LookRotation(pitch.Forward, Vector3.up));
			go.transform.localScale = Vector3.one * pitch.Unit;
			EditorSceneManager.MarkSceneDirty(go.scene);
			EditorSceneManager.SaveScene(go.scene);
		}
	}
}
