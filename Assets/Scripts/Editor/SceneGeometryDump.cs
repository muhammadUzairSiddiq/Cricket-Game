using System.IO;
using System.Text;
using UnityEditor;
using UnityEngine;

namespace CricketGame.EditorTools
{
	/// <summary>Writes world-space bounds of the key cricket objects to Logs/SceneGeometry.txt.</summary>
	public static class SceneGeometryDump
	{
		[MenuItem("Cricket Game/Debug/Dump Scene Geometry")]
		public static void Dump()
		{
			var sb = new StringBuilder();
			foreach (var t in Object.FindObjectsByType<Transform>(FindObjectsInactive.Include, FindObjectsSortMode.None))
			{
				string n = t.name.ToLowerInvariant();
				bool key = t.parent == null || n.Contains("pitch") || n.Contains("wicket") || n.Contains("ground") || n.Contains("spawn")
					|| n.Contains("target") || n.Contains("stadium") || n.Contains("bowler") || n.Contains("batsman") || n.Contains("stump")
					|| n.Contains("length") || n.Contains("plane") || n.Contains("light") || n.Contains("cam") || n.Contains("crease");
				if (!key) continue;
				var r = t.GetComponent<Renderer>();
				string b = r != null ? $" bounds c={r.bounds.center:F2} size={r.bounds.size:F2}" : "";
				sb.AppendLine($"{Path(t)} | pos={t.position:F2} rot={t.eulerAngles:F0} lossy={t.lossyScale:F3}{b}");
			}
			var anims = Object.FindObjectsByType<Animator>(FindObjectsInactive.Include, FindObjectsSortMode.None);
			foreach (var a in anims)
			{
				var rs = a.GetComponentsInChildren<Renderer>(true);
				if (rs.Length == 0) continue;
				Bounds bb = rs[0].bounds;
				foreach (var r in rs) bb.Encapsulate(r.bounds);
				sb.AppendLine($"ANIMATOR {Path(a.transform)} | pos={a.transform.position:F2} lossy={a.transform.lossyScale:F3} height={bb.size.y:F2}");
			}
			sb.AppendLine("RenderSettings skybox=" + RenderSettings.skybox + " fog=" + RenderSettings.fog + " ambient=" + RenderSettings.ambientMode);
			File.WriteAllText("Logs/SceneGeometry.txt", sb.ToString());
			Debug.Log("Scene geometry written to Logs/SceneGeometry.txt");
		}

		private static string Path(Transform t)
		{
			string p = t.name;
			while (t.parent != null) { t = t.parent; p = t.name + "/" + p; }
			return p;
		}
	}
}
