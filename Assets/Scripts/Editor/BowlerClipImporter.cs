using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using CricketGame.Gameplay;

namespace CricketGame.EditorTools
{
	/// <summary>
	/// Imports the bowling actions made in Blender (docs/design/CLIP_CONTRACT.md): bowl_*.fbx becomes a Humanoid clip with
	/// the OnBallReleased event at its release time, plus Resources/Bowling/bowl_x.overrideController for the existing Animator.
	/// </summary>
	public class BowlerClipImporter : AssetPostprocessor
	{
		private const string Source = "Tools/Blender/out/anims", Root = "Assets/MODELS/Animations/Bowling/", Out = "Assets/Resources/Bowling/";
		private const string Controller = "Assets/MODELS/Animations/AnimatorController/BowlerAnimatorController.controller";

		[Serializable] private class Clip { public string file = "", name = ""; public float fps = 60f, endFrame = 0f, releaseTime = 0f; public float[] releasePoint = new float[0], root = new float[0]; public bool loop = false; }
		[Serializable] private class ClipList { public Clip[] clips = new Clip[0]; }

		private static readonly string[] LeftArmers = { "bowl_idris", "bowl_kwame", "bowl_tobias", "bowl_nuwan" };

		private static Clip[] Read()
		{
			string p = Root + "clips.json";
			return File.Exists(p) ? JsonUtility.FromJson<ClipList>(File.ReadAllText(p)).clips : new Clip[0];
		}

		private void OnPreprocessModel()
		{
			if (!assetPath.StartsWith(Root)) return;
			var mi = (ModelImporter)assetImporter;
			mi.animationType = ModelImporterAnimationType.Human;
			mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
			mi.materialImportMode = ModelImporterMaterialImportMode.None;
			mi.importAnimation = true;
			mi.resampleCurves = true;
			mi.animationCompression = ModelImporterAnimationCompression.Optimal;
			mi.animationRotationError = 0.1f; mi.animationPositionError = 0.1f; mi.animationScaleError = 0.5f;
		}

		private void OnPreprocessAnimation()
		{
			if (!assetPath.StartsWith(Root)) return;
			var mi = (ModelImporter)assetImporter;
			var info = Read().Where(c => c.file == Path.GetFileName(assetPath)).ToArray();
			var takes = mi.defaultClipAnimations;
			var made = new List<ModelImporterClipAnimation>();
			foreach (var t in takes)
			{
				string name = t.takeName.Split('|').Last();
				var c = info.FirstOrDefault(i => i.name == name) ?? (takes.Length == 1 && info.Length == 1 ? info[0] : null);
				if (c == null) continue;
				t.name = Path.GetFileNameWithoutExtension(assetPath) + "_" + c.name;
				t.loopTime = c.loop;
				// the run-up travels, the height stays in the clip, the facing stays as animated
				t.lockRootRotation = true; t.keepOriginalOrientation = true;
				t.lockRootHeightY = true; t.keepOriginalPositionY = true;
				t.lockRootPositionXZ = c.name != "Bowl"; t.keepOriginalPositionXZ = true;
				if (c.releaseTime > 0f)
				{
					float length = (t.lastFrame - t.firstFrame) / c.fps;
					t.events = new[] { new AnimationEvent { functionName = "OnBallReleased", time = c.releaseTime / length, messageOptions = SendMessageOptions.DontRequireReceiver } };
				}
				made.Add(t);
			}
			if (made.Count > 0) mi.clipAnimations = made.ToArray();
			else Debug.LogError("[BowlerClips] no clip of clips.json matches the takes in " + assetPath + ": " + string.Join(", ", takes.Select(t => t.takeName)));
		}

		[MenuItem("Cricket Game/Players/Import Bowling Actions")]
		public static void Import()
		{
			Directory.CreateDirectory(Root); Directory.CreateDirectory(Out);
			if (!File.Exists(Source + "/clips.json")) { Debug.LogError("[BowlerClips] nothing exported yet"); return; }
			File.Copy(Source + "/clips.json", Root + "clips.json", true);
			var files = Directory.GetFiles(Source, "bowl_*.fbx").Select(Path.GetFileName).ToArray();
			foreach (var f in files) File.Copy(Source + "/" + f, Root + f, true);
			AssetDatabase.Refresh();
			var original = AssetDatabase.LoadAssetAtPath<RuntimeAnimatorController>(Controller);
			foreach (var f in files)
			{
				AssetDatabase.ImportAsset(Root + f, ImportAssetOptions.ForceUpdate);
				var bowl = AssetDatabase.LoadAllAssetsAtPath(Root + f).OfType<AnimationClip>().FirstOrDefault(c => c.name.EndsWith("_Bowl") && !c.name.StartsWith("__preview__"));
				if (bowl == null) { Debug.LogError("[BowlerClips] no Bowl clip in " + f); continue; }
				if (!bowl.isHumanMotion) Debug.LogError("[BowlerClips] " + f + " did not become humanoid");
				string path = Out + Path.GetFileNameWithoutExtension(f) + "_clips.overrideController";
				var o = AssetDatabase.LoadAssetAtPath<AnimatorOverrideController>(path);
				if (o == null) { o = new AnimatorOverrideController(original); AssetDatabase.CreateAsset(o, path); }
				var pairs = new List<KeyValuePair<AnimationClip, AnimationClip>>();
				o.GetOverrides(pairs);
				// every bowling clip of the old controller becomes this action; standing idles stay
				for (int i = 0; i < pairs.Count; i++)
					pairs[i] = new KeyValuePair<AnimationClip, AnimationClip>(pairs[i].Key, pairs[i].Key.events.Any(e => e.functionName == "OnBallReleased") ? bowl : null);
				o.ApplyOverrides(pairs);
				EditorUtility.SetDirty(o);
				var c = Read().First(x => x.file == f && x.name == "Bowl");
				string ap = Out + Path.GetFileNameWithoutExtension(f) + ".asset";
				var a = AssetDatabase.LoadAssetAtPath<BowlerAction>(ap);
				if (a == null) { a = ScriptableObject.CreateInstance<BowlerAction>(); AssetDatabase.CreateAsset(a, ap); }
				var body = AssetDatabase.LoadAssetAtPath<GameObject>(Root + f).GetComponent<Animator>();
				a.controller = o; a.releaseTime = c.releaseTime;
				a.releaseAcross = c.releasePoint.Length > 2 ? c.releasePoint[0] : 0f;
				a.releaseAlong = c.releasePoint.Length > 2 ? c.releasePoint[2] : 0f;
				a.humanScale = body != null ? body.humanScale : 1f;
				a.travel = new AnimationCurve(c.root.Select((m, i) => new Keyframe(i * 0.1f, m)).ToArray());
				for (int i = 0; i < a.travel.length; i++) a.travel.SmoothTangents(i, 0f);
				a.leftArm = LeftArmers.Contains(Path.GetFileNameWithoutExtension(f));
				EditorUtility.SetDirty(a);
				Debug.Log($"[BowlerClips] {f}: {bowl.length:0.00} s, travels {bowl.averageSpeed.z * bowl.length:0.0} m, replaces {pairs.Count(p => p.Value != null)} clips");
			}
			AssetDatabase.SaveAssets();
		}
	}
}
