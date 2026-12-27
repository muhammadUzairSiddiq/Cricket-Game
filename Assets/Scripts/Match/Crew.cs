using System.Collections;
using UnityEngine;
using CricketGame.Batting;
using CricketGame.Gameplay;

namespace CricketGame.Match
{
	/// <summary>
	/// Everybody on the field who is neither bowling, fielding nor facing: the two umpires with their signals, and the
	/// batter at the other end. Also runs the two batters between the wickets.
	/// </summary>
	public class Crew : MonoBehaviour
	{
		public enum Signal { None, Out, Four, Six, Wide, NoBall, FreeHit }

		private Ground ground;
		private Vector3 bowlerEnd;
		private Actor umpire, square;
		private BatsmanRig partner;
		private Actor partnerBody;
		private GameObject source;
		private float side = 1f;     // which side of the wicket the runner stands, along ground.Right
		private Coroutine running;

		public Transform Umpire => umpire != null ? umpire.transform : null;
		public Transform Partner => partner != null && partner.gameObject.activeSelf ? partner.transform : null;

		public void Build(GameObject prefab, Ground g, Vector3 bowlerEndAt, Color kit, string bat)
		{
			ground = g; bowlerEnd = bowlerEndAt;
			if (umpire == null || source != prefab)
			{
				if (umpire != null) Destroy(umpire.gameObject);
				if (square != null) Destroy(square.gameObject);
				source = prefab;
				umpire = Official(prefab, "Umpire"); square = Official(prefab, "Umpire (square leg)");
			}
			if (partner == null)
			{
				partner = BatsmanRig.Spawn(transform);
				if (partner != null)
				{
					partner.name = "Non-striker";
					partner.transform.localScale = Vector3.one * BatsmanRig.BodyScale;
					partner.enabled = false;
					partnerBody = Actor.On(partner.gameObject); partnerBody.Own = 1f;
				}
			}
			if (partner != null) { FieldingTeam.Tint(partner.transform, kit); GearLook.Bat(partner.transform, bat, false); }
		}

		private Actor Official(GameObject prefab, string label)
		{
			var go = FieldingTeam.Extra(prefab, transform, label);
			var a = FieldingTeam.Body(go);
			var block = new MaterialPropertyBlock();
			foreach (var r in go.GetComponentsInChildren<Renderer>(true))
			{
				bool top = r.name.Contains("_Jersey"), legs = r.name.Contains("_Trousers"), shoes = r.name.Contains("_Shoes");
				if (!top && !legs && !shoes) continue;
				block.Clear();
				block.SetColor("_BaseColor", top ? new Color(0.93f, 0.94f, 0.95f) : legs ? new Color(0.045f, 0.047f, 0.055f) : new Color(0.10f, 0.09f, 0.085f));
				r.SetPropertyBlock(block);
			}
			Transform head = null;
			foreach (var t in go.GetComponentsInChildren<Transform>(true)) if (t.name == "Head") head = t;
			if (head != null) Hat(head, go.transform);
			return a;
		}

		/// <summary>White wide-brimmed hat, turned from a profile.</summary>
		private static void Hat(Transform head, Transform body)
		{
			float[] r = { 0f, 0.055f, 0.088f, 0.099f, 0.104f, 0.106f, 0.155f, 0.198f, 0.200f, 0.155f, 0.104f }, y = { 0.118f, 0.117f, 0.108f, 0.085f, 0.04f, 0.012f, 0.004f, -0.014f, -0.018f, -0.002f, 0.002f };
			const int n = 28;
			var v = new Vector3[r.Length * (n + 1)]; var tri = new int[(r.Length - 1) * n * 6]; int k = 0;
			for (int i = 0; i < r.Length; i++)
				for (int j = 0; j <= n; j++) { float a = j * Mathf.PI * 2f / n; v[i * (n + 1) + j] = new Vector3(Mathf.Sin(a) * r[i] * 0.92f, y[i] + (i >= 6 && i <= 9 ? Mathf.Abs(Mathf.Sin(a)) * 0.012f : 0f), Mathf.Cos(a) * r[i] * 1.08f); }
			for (int i = 0; i < r.Length - 1; i++)
				for (int j = 0; j < n; j++)
				{
					int a = i * (n + 1) + j, b = a + n + 1;
					tri[k++] = a; tri[k++] = b; tri[k++] = a + 1; tri[k++] = a + 1; tri[k++] = b; tri[k++] = b + 1;
				}
			var m = new Mesh { name = "Hat", vertices = v, triangles = tri }; m.RecalculateNormals(); m.RecalculateBounds();
			var go = new GameObject("Hat"); go.AddComponent<MeshFilter>().sharedMesh = m;
			go.AddComponent<MeshRenderer>().sharedMaterial = RuntimeMaterials.Lit(new Color(0.90f, 0.89f, 0.85f), 0.05f);
			go.transform.SetParent(body, false);
			go.transform.position = head.position + body.up * (0.158f * body.lossyScale.y) + body.forward * (0.012f * body.lossyScale.y);
			go.transform.rotation = body.rotation * Quaternion.Euler(-6f, 0f, 0f);
			go.transform.localScale = Vector3.one * 1.1f;
			go.transform.SetParent(head, true);
		}

		public void SetVisible(bool officials, bool runner)
		{
			if (umpire != null) umpire.gameObject.SetActive(officials);
			if (square != null) square.gameObject.SetActive(officials);
			if (partner != null) partner.gameObject.SetActive(runner);
		}

		/// <summary>Before a ball. bowlerSide: which side of the wicket the bowler comes from, along ground.Right.</summary>
		public void Place(bool leftHanded, float bowlerSide)
		{
			if (running != null) StopCoroutine(running);
			running = null;
			side = bowlerSide > 0f ? -1f : 1f;
			Vector3 eye = ground.Striker + Vector3.up;
			if (umpire != null) { umpire.PlaceAt(OnGrass(bowlerEnd - ground.Forward * 1.75f + ground.Right * (side * 0.22f)), ground.Striker); umpire.LookAt = null; umpire.LookPoint = eye; umpire.HoldNow(Posture.HandsBehind); }
			if (square != null) { square.PlaceAt(ground.Spot(-90f, 19f, leftHanded), ground.Striker); square.LookAt = null; square.LookPoint = eye; square.HoldNow(Posture.HandsBehind); }
			if (partner != null)
			{
				partnerBody.PlaceAt(OnGrass(bowlerEnd + ground.Forward * 0.55f + ground.Right * (side * 1.25f)), ground.Striker);
				partnerBody.LookAt = null; partnerBody.LookPoint = eye; partnerBody.HoldNow(Posture.Partner);
			}
		}

		private Vector3 OnGrass(Vector3 p) { p.y = ground.Y; return p; }

		public void WalkIn()
		{
			if (umpire != null) umpire.Hold(Posture.Watching, 0.9f);
			if (square != null) square.Hold(Posture.Watching, 1.1f);
		}

		public void Released(Transform ball)
		{
			if (umpire != null) umpire.LookAt = ball;
			if (square != null) square.LookAt = ball;
			if (partner == null || !partner.gameObject.activeSelf) return;
			partnerBody.LookAt = ball;
			partnerBody.Hold(Posture.BackingUp, 0.3f);
			partnerBody.MoveTo(partner.transform.position + ground.Forward * 1.1f, 0.9f);
		}

		public void Watch(Transform ball) { if (umpire != null) umpire.LookAt = ball; if (square != null) square.LookAt = ball; if (partnerBody != null) partnerBody.LookAt = ball; }

		/// <summary>Both batters run; each run takes the given time.</summary>
		public void Run(BatsmanRig striker, int runs, float seconds, float wait)
		{
			if (runs <= 0 || striker == null || partner == null || !partner.gameObject.activeSelf) return;
			if (running != null) StopCoroutine(running);
			running = StartCoroutine(Running(striker, runs, seconds, wait));
		}

		private IEnumerator Running(BatsmanRig striker, int runs, float seconds, float wait)
		{
			for (float t = 0f; t < wait; t += Time.deltaTime) yield return null;
			if (striker == null) yield break;
			var a = striker.Body; striker.HandOver();
			Vector3 near = ground.Striker - ground.Forward * 1.0f, far = bowlerEnd + ground.Forward * 1.0f;
			bool out1 = true;
			for (int i = 0; i < runs; i++)
			{
				if (striker == null || partner == null) yield break;
				a.MoveTo(OnGrass((out1 ? far : near) - ground.Right * (side * 1.35f)), seconds);
				partnerBody.MoveTo(OnGrass((out1 ? near : far) + ground.Right * (side * 1.35f)), seconds);
				a.Hold(Posture.BackingUp, 0.3f); partnerBody.Hold(Posture.BackingUp, 0.3f);
				for (float t = 0f; t < seconds; t += Time.deltaTime) yield return null;
				out1 = !out1;
			}
			if (a != null) { a.Hold(Posture.Partner, 0.7f); a.Face(ground.Centre); }
			if (partnerBody != null) { partnerBody.Hold(Posture.Partner, 0.7f); partnerBody.Face(ground.Centre); }
		}

		/// <summary>The umpire's signal, facing the camera side. Returns how long it takes.</summary>
		public float Give(Signal s)
		{
			if (umpire == null) return 0f;
			var a = umpire; a.LookAt = null; a.LookPoint = null;
			switch (s)
			{
				case Signal.Out: a.Do((0f, Posture.Stand, 0.3f), (0.35f, Posture.Out, 0.4f), (2.4f, Posture.Stand, 0.6f)); return 2.2f;
				case Signal.Six: a.Do((0f, Posture.Stand, 0.2f), (0.25f, Posture.ArmsUp, 0.45f), (2.2f, Posture.Stand, 0.6f)); return 2.0f;
				case Signal.Four: a.Do((0f, Posture.FourIn, 0.35f), (0.45f, Posture.FourOut, 0.3f), (0.8f, Posture.FourIn, 0.3f), (1.15f, Posture.FourOut, 0.3f), (1.5f, Posture.FourIn, 0.3f), (1.9f, Posture.Stand, 0.5f)); return 1.9f;
				case Signal.Wide: a.Do((0f, Posture.Stand, 0.2f), (0.2f, Posture.Wide1, 0.4f), (1.8f, Posture.Stand, 0.5f)); return 1.7f;
				case Signal.NoBall: a.Do((0f, Posture.Stand, 0.2f), (0.2f, Posture.NoBall, 0.35f), (1.8f, Posture.Stand, 0.5f)); return 1.7f;
				default: return 0f;
			}
		}
	}
}
