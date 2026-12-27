using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using CricketGame.Batting;

namespace CricketGame.EditorTools
{
	/// <summary>
	/// Imports the batting clips. Shots.fbx + Shots.json (Tools/Blender/shots_v2/export_unity.py) hold the stance with the toe tap,
	/// the backlift and all shots; Batsman.fbx still gives the clips that have no new version (Celebrate, Bowled_Reaction, ...).
	/// After a new export run "Cricket Game > Players > Install Shots".
	/// </summary>
	public class BatsmanImporter : AssetPostprocessor
	{
		private const string Fbx = "Assets/MODELS/Batsman/Batsman.fbx";
		private const string Json = "Assets/MODELS/Batsman/clips.json";
		private const string PrefabPath = "Assets/Resources/Players/Batsman.prefab";
		private const string BowlerMats = "Assets/MODELS/Animations/Materials/Bowler/";

		private const string ShotsFbx = "Assets/MODELS/Batsman/Shots.fbx", ShotsJson = "Assets/MODELS/Batsman/Shots.json", ShotsInfo = "Assets/MODELS/Batsman/shots_info.json";

		private void OnPreprocessModel()
		{
			if (assetPath != Fbx && assetPath != ShotsFbx) return;
			var mi = (ModelImporter)assetImporter;
			mi.animationType = ModelImporterAnimationType.Legacy;
			mi.importAnimation = true;
			mi.importCameras = mi.importLights = false;
			mi.animationCompression = ModelImporterAnimationCompression.KeyframeReduction;
			mi.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
			mi.isReadable = false;
		}

		private void OnPreprocessAnimation()
		{
			if (assetPath != Fbx && assetPath != ShotsFbx) return;
			var mi = (ModelImporter)assetImporter;
			var clips = mi.defaultClipAnimations;
			foreach (var c in clips)
			{
				int bar = c.name.LastIndexOf('|');
				if (bar >= 0) c.name = c.name.Substring(bar + 1);
				bool loop = c.name.StartsWith("Idle") || c.name == "Run";
				c.wrapMode = loop ? WrapMode.Loop : WrapMode.ClampForever;
				c.loopTime = loop;
			}
			mi.clipAnimations = clips;
		}

		// ------------------------------------------------------------------ the bat turns in the hands, so every clip moves it
		[System.Serializable] private class ShotClip { public string name; public int fps, endFrame, contactFrame; public float touch, contactTime; public Vector3 sweetSpot; public float[] bat; }
		[System.Serializable] private class ShotList { public ShotClip[] clips; }
		private static ShotList shots;

		private static ShotList Shots()
		{
			if (shots == null && File.Exists(ShotsJson)) shots = JsonUtility.FromJson<ShotList>(File.ReadAllText(ShotsJson));
			return shots;
		}

		/// <summary>Adds the movement of the "Bat" holder under the right hand, from the hand position, handle and face of every frame.</summary>
		private void OnPostprocessAnimation(GameObject root, AnimationClip clip)
		{
			if (assetPath != ShotsFbx) return;
			shots = null;
			var c = Shots()?.clips.FirstOrDefault(x => x.name == clip.name);
			var hand = root.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == "RightHand");
			if (c == null || hand == null) { Debug.LogError("[BatsmanImporter] no bat movement for " + clip.name); return; }
			// how the empty holder of the player models lies: the toe along BatSweetSpot, the face towards its smaller offset
			var old = AssetDatabase.LoadAssetAtPath<GameObject>(Fbx);
			var sweet = old == null ? null : old.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == "BatSweetSpot");
			if (sweet == null) { Debug.LogError("[BatsmanImporter] BatSweetSpot missing in " + Fbx); return; }
			Vector3 toe = GearLook.Main(sweet.localPosition), face = GearLook.Main(sweet.localPosition - Vector3.Scale(sweet.localPosition, new Vector3(Mathf.Abs(toe.x), Mathf.Abs(toe.y), Mathf.Abs(toe.z))));
			Quaternion holder = Quaternion.Inverse(Quaternion.LookRotation(face, -toe));
			string path = AnimationUtility.CalculateTransformPath(hand, root.transform) + "/Bat";
			var k = new Keyframe[7][]; int n = c.endFrame + 1;
			for (int j = 0; j < 7; j++) k[j] = new Keyframe[n];
			Quaternion last = Quaternion.identity;
			for (int f = 0; f < n; f++)
			{
				float t = f / 60f; int i = f * 9;
				clip.SampleAnimation(root, Mathf.Min(t, clip.length));
				Vector3 H = new Vector3(c.bat[i], c.bat[i + 1], c.bat[i + 2]), down = new Vector3(c.bat[i + 3], c.bat[i + 4], c.bat[i + 5]), front = new Vector3(c.bat[i + 6], c.bat[i + 7], c.bat[i + 8]);
				Vector3 p = hand.InverseTransformPoint(root.transform.TransformPoint(H));
				Quaternion q = Quaternion.Inverse(hand.rotation) * (root.transform.rotation * Quaternion.LookRotation(front, -down) * holder);
				if (f > 0 && Quaternion.Dot(q, last) < 0f) q = new Quaternion(-q.x, -q.y, -q.z, -q.w);
				last = q;
				float[] v = { p.x, p.y, p.z, q.x, q.y, q.z, q.w };
				for (int j = 0; j < 7; j++) k[j][f] = new Keyframe(t, v[j]);
			}
			string[] prop = { "m_LocalPosition.x", "m_LocalPosition.y", "m_LocalPosition.z", "m_LocalRotation.x", "m_LocalRotation.y", "m_LocalRotation.z", "m_LocalRotation.w" };
			for (int j = 0; j < 7; j++)
			{
				var curve = new AnimationCurve(k[j]);
				for (int f = 0; f < n; f++) { AnimationUtility.SetKeyLeftTangentMode(curve, f, AnimationUtility.TangentMode.Linear); AnimationUtility.SetKeyRightTangentMode(curve, f, AnimationUtility.TangentMode.Linear); }
				clip.SetCurve(path, typeof(Transform), prop[j], curve);
			}
		}

		/// <summary>All batting clips by name: the new ones, then the old ones without a new version (with the bat still in its old place in the hands).</summary>
		public static void AddClips(Animation anim)
		{
			var own = AssetDatabase.LoadAllAssetsAtPath(ShotsFbx).OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview")).ToList();
			foreach (var c in own) anim.AddClip(c, c.name);
			var names = own.Select(c => c.name).ToList();
			foreach (var c in AssetDatabase.LoadAllAssetsAtPath(Fbx).OfType<AnimationClip>())
				if (!c.name.StartsWith("__preview") && !names.Contains(c.name) && Kept.Contains(c.name)) anim.AddClip(c, c.name);
		}

		private static readonly string[] Kept = { "Celebrate", "Bowled_Reaction" };
		public static TextAsset ClipInfo => AssetDatabase.LoadAssetAtPath<TextAsset>(File.Exists(ShotsInfo) ? ShotsInfo : Json);

		/// <summary>Takes a new Shots.fbx / Shots.json and gives the clips to every batter prefab.</summary>
		[MenuItem("Cricket Game/Players/Install Shots")]
		public static void InstallShots()
		{
			shots = null;
			var list = Shots();
			if (list == null) { Debug.LogError("[BatsmanImporter] Missing " + ShotsJson); return; }
			var inv = System.Globalization.CultureInfo.InvariantCulture;
			var lines = list.clips.Select(c => $"{{\"name\":\"{c.name}\",\"fps\":{c.fps},\"endFrame\":{c.endFrame},\"contactFrame\":{c.contactFrame},\"touch\":{c.touch.ToString(inv)},\"contactTime\":{c.contactTime.ToString(inv)},\"sweetSpot\":{{\"x\":{c.sweetSpot.x.ToString(inv)},\"y\":{c.sweetSpot.y.ToString(inv)},\"z\":{c.sweetSpot.z.ToString(inv)}}}}}").ToList();
			foreach (var l in File.ReadAllLines(Json)) foreach (var n in Kept) if (l.Contains("\"" + n + "\"")) lines.Add(l.TrimEnd().TrimEnd(','));
			File.WriteAllText(ShotsInfo, "{\"clips\":[\n" + string.Join(",\n", lines) + "\n]}\n");
			AssetDatabase.Refresh();
			AssetDatabase.ImportAsset(ShotsFbx, ImportAssetOptions.ForceUpdate);
			foreach (var path in Directory.GetFiles("Assets/Resources/Players", "*.prefab").Select(p => p.Replace("\\", "/")))
			{
				var go = PrefabUtility.LoadPrefabContents(path);
				var rig = go.GetComponent<BatsmanRig>();
				if (rig != null)
				{
					Object.DestroyImmediate(go.GetComponent<Animation>());
					var anim = go.AddComponent<Animation>();
					anim.playAutomatically = false; anim.cullingType = AnimationCullingType.AlwaysAnimate;
					AddClips(anim);
					rig.clipInfo = ClipInfo;
					PrefabUtility.SaveAsPrefabAsset(go, path);
					Debug.Log($"[BatsmanImporter] {go.name}: {anim.GetClipCount()} clips");
				}
				PrefabUtility.UnloadPrefabContents(go);
			}
			AssetDatabase.SaveAssets();
		}

		[System.Serializable] private class NewClip { public string file, name; public float fps, contactTime, touch = 1f; public int endFrame, contactFrame = -1; public float[] sweetSpot; }
		[System.Serializable] private class NewList { public NewClip[] clips; }

		/// <summary>Takes the batting set of docs/design/CLIP_CONTRACT.md (body, bat and every shot in one file) when it has been exported.</summary>
		[MenuItem("Cricket Game/Players/Import Batting Set")]
		public static void ImportSet()
		{
			const string src = "Tools/Blender/out/anims/", file = "bat_common.fbx";
			if (!File.Exists(src + file)) return;
			var list = JsonUtility.FromJson<NewList>(File.ReadAllText(src + "clips.json").Replace("\"sweetSpot\": null", "\"sweetSpot\": []")).clips.Where(c => c.file == file);
			var inv = System.Globalization.CultureInfo.InvariantCulture;
			string V(float[] v, int i) => (v != null && v.Length > i ? v[i] : 0f).ToString(inv);
			File.WriteAllText(Json, "{\"clips\":[\n" + string.Join(",\n", list.Select(c =>
				$"{{\"name\":\"{c.name}\",\"fps\":{(int)c.fps},\"endFrame\":{c.endFrame},\"contactFrame\":{(c.contactTime > 0f ? c.contactFrame : -1)},\"touch\":{c.touch.ToString(inv)},\"contactTime\":{c.contactTime.ToString(inv)},\"sweetSpot\":{{\"x\":{V(c.sweetSpot, 0)},\"y\":{V(c.sweetSpot, 1)},\"z\":{V(c.sweetSpot, 2)}}}}}")) + "\n]}\n");
			File.Copy(src + file, Fbx, true);
			AssetDatabase.Refresh();
			AssetDatabase.ImportAsset(Fbx, ImportAssetOptions.ForceUpdate);
			BuildPrefab();
		}

		[MenuItem("Cricket Game/Rebuild Batsman Prefab")]
		public static void BuildPrefab()
		{
			var model = AssetDatabase.LoadAssetAtPath<GameObject>(Fbx);
			if (model == null) { Debug.LogError("[BatsmanImporter] Missing " + Fbx); return; }
			Directory.CreateDirectory(Path.GetDirectoryName(PrefabPath));
			var go = (GameObject)PrefabUtility.InstantiatePrefab(model);
			foreach (var r in go.GetComponentsInChildren<Renderer>(true))
			{
				var mats = r.sharedMaterials;
				for (int i = 0; i < mats.Length; i++)
				{
					if (mats[i] == null) continue;
					string n = mats[i].name;
					string file = n.StartsWith("SkinMaterial") ? "CricketBowlerSkin" : n.StartsWith("BodyMaterial") ? "CricketBowlerBody"
						: n.StartsWith("Beard") ? "CricketBowlerBeard" : n.StartsWith("Hair") ? "CricketBowlerHair" : n.StartsWith("Eye") ? "CricketBowlerEye"
						: n.StartsWith("FootWear") ? "CricketBowlerFootWear" : n.StartsWith("OutfitBottom") ? "CricketBowlerOutfitBottom"
						: n.StartsWith("OutfitTop") ? "CricketBowlerOutfitTop" : n.StartsWith("Teeth") ? "CricketBowlerTeeth" : null;
					var m = file != null ? AssetDatabase.LoadAssetAtPath<Material>(BowlerMats + file + ".mat") : null;
					if (m != null) mats[i] = m;
				}
				r.sharedMaterials = mats;
			}
			var rig = go.GetComponent<BatsmanRig>();
			if (rig == null) rig = go.AddComponent<BatsmanRig>();
			rig.clipInfo = ClipInfo;
			var anim = go.GetComponent<Animation>();
			if (anim == null) anim = go.AddComponent<Animation>();
			anim.playAutomatically = false;
			anim.cullingType = AnimationCullingType.AlwaysAnimate;
			AddClips(anim);
			PrefabUtility.SaveAsPrefabAsset(go, PrefabPath);
			Object.DestroyImmediate(go);
			AssetDatabase.SaveAssets();
			Debug.Log("[BatsmanImporter] Built " + PrefabPath);
		}
	}
}
