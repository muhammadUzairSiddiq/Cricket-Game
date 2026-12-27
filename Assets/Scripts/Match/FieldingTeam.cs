using System.Collections.Generic;
using UnityEngine;

namespace CricketGame.Match
{
	/// <summary>
	/// The fielders on the grass. They reuse the bowler model; what they do is decided by <see cref="FieldSim"/>
	/// and only played back here.
	/// </summary>
	public class FieldingTeam : MonoBehaviour
	{
		private class Man { public Transform T; public Actor A; public Vector3 Home; public bool Keeper; }

		private readonly List<Man> men = new List<Man>();
		private Ground ground;
		private GameObject source;

		public readonly List<Vector3> Spots = new List<Vector3>();
		public readonly List<string> Names = new List<string>();
		public FieldSim.Place[] Current { get; private set; } = FieldSim.Balanced;

		public void Build(GameObject bowlerPrefab, Ground g, Color kit)
		{
			bowlerPrefab = CricketGame.Gameplay.PlayerBody.Club(bowlerPrefab);
			ground = g;
			if (source != bowlerPrefab || men.Count == 0)
			{
				foreach (var m in men) if (m.T != null) Destroy(m.T.gameObject);
				men.Clear();
				source = bowlerPrefab;
				for (int i = 0; i < 9; i++) men.Add(Make(bowlerPrefab));
				men.Add(MakeKeeper() ?? Make(bowlerPrefab));
			}
			Paint(kit);
		}

		public void Paint(Color kit)
		{
			var block = new MaterialPropertyBlock();
			foreach (var m in men) Tint(m.T, kit, block);
		}

		/// <summary>Colours shirt and trousers without touching the shared materials.</summary>
		public static void Tint(Transform root, Color kit, MaterialPropertyBlock block = null)
		{
			if (root == null) return;
			block = block ?? new MaterialPropertyBlock();
			foreach (var r in root.GetComponentsInChildren<Renderer>(true))
			{
				bool top = r.name.StartsWith("OufitTop"), bottom = r.name.StartsWith("OufitBottom");
				if (r.name.StartsWith("Club") && (r.name.Contains("_Jersey") || r.name.Contains("_Trousers") || r.name.Contains("_Helmet")))
				{
					// the club player's kit is a plain white texture with the folds in it: colour goes over it
					block.Clear();
					block.SetColor("_BaseColor", r.name.Contains("_Jersey") ? kit : new Color(kit.r * 0.8f, kit.g * 0.8f, kit.b * 0.8f));
					r.SetPropertyBlock(block);
					continue;
				}
				if (!top && !bottom) continue;
				if (kit == Color.white) { r.SetPropertyBlock(null); continue; }
				block.Clear();
				block.SetColor("_BaseColor", bottom ? kit * 0.75f : kit);
				block.SetTexture("_BaseMap", Texture2D.whiteTexture);
				r.SetPropertyBlock(block);
			}
		}

		private Man Make(GameObject prefab)
		{
			// Built under an inactive holder so the bowler's gameplay scripts never wake up
			var holder = new GameObject("holder");
			holder.SetActive(false);
			var go = Instantiate(prefab, holder.transform);
			foreach (var mb in go.GetComponentsInChildren<MonoBehaviour>(true)) DestroyImmediate(mb);
			foreach (var c in go.GetComponentsInChildren<Collider>(true)) DestroyImmediate(c);
			foreach (var rb in go.GetComponentsInChildren<Rigidbody>(true)) DestroyImmediate(rb);
			foreach (var a in go.GetComponentsInChildren<AudioSource>(true)) DestroyImmediate(a);
			go.name = "Fielder";
			go.tag = "Untagged";
			foreach (var r in go.GetComponentsInChildren<Renderer>(true))
			{
				if (r.name.StartsWith("Teeth") || r.name.StartsWith("Eye")) r.enabled = false; // never seen at this range
				if (r is SkinnedMeshRenderer s) { s.quality = SkinQuality.Bone2; s.updateWhenOffscreen = false; }
			}
			go.transform.SetParent(transform, false);
			Destroy(holder);
			return new Man { T = go.transform, A = Body(go) };
		}

		/// <summary>The club batter has what a keeper wears: helmet, gloves and pads. Only the bat stays in the bag.</summary>
		private Man MakeKeeper()
		{
			var rig = CricketGame.Batting.BatsmanRig.Spawn(transform);
			if (rig == null) return null;
			rig.name = "Keeper"; rig.enabled = false;
			rig.transform.localScale = Vector3.one * CricketGame.Batting.BatsmanRig.BodyScale;
			foreach (var t in rig.GetComponentsInChildren<Transform>(true))
				if (t.name == "BatSweetSpot" && t.parent != null) foreach (var r in t.parent.GetComponentsInChildren<Renderer>(true)) if (!(r is SkinnedMeshRenderer)) r.enabled = false;
			rig.Body.Own = 1f;
			return new Man { T = rig.transform, A = rig.Body };
		}

		/// <summary>Takes the clips off a body and lets <see cref="Actor"/> move it.</summary>
		public static Actor Body(GameObject go)
		{
			var an = go.GetComponentInChildren<Animator>();
			if (an != null) DestroyImmediate(an);
			return Actor.On(go);
		}

		/// <summary>A body for somebody who only stands or runs on the field: umpires.</summary>
		public static GameObject Extra(GameObject prefab, Transform parent, string label)
		{
			var holder = new GameObject("holder"); holder.SetActive(false);
			var go = Instantiate(CricketGame.Gameplay.PlayerBody.Club(prefab), holder.transform);
			foreach (var mb in go.GetComponentsInChildren<MonoBehaviour>(true)) DestroyImmediate(mb);
			foreach (var c in go.GetComponentsInChildren<Collider>(true)) DestroyImmediate(c);
			foreach (var rb in go.GetComponentsInChildren<Rigidbody>(true)) DestroyImmediate(rb);
			foreach (var a in go.GetComponentsInChildren<AudioSource>(true)) DestroyImmediate(a);
			go.name = label; go.tag = "Untagged";
			go.transform.SetParent(parent, false);
			Destroy(holder);
			return go;
		}

		public void SetVisible(bool on) { foreach (var m in men) if (m.T != null) m.T.gameObject.SetActive(on); }

		public void Place(FieldSim.Place[] field, bool leftHanded, bool spin, Vector3 bowlerEnd)
		{
			Current = field; standingUp = spin;
			Spots.Clear(); Names.Clear();
			for (int i = 0; i < men.Count; i++)
			{
				Vector3 p; string n; var m = men[i];
				m.Keeper = i >= field.Length;
				if (!m.Keeper) { p = ground.Spot(field[i].Angle, field[i].Distance, leftHanded); n = field[i].Name; }
				// up to the stumps for spin; well back for pace, a step outside off stump
				else { p = spin ? ground.Spot(180f, 1.15f, leftHanded) + ground.Direction(90f, leftHanded) * 0.62f : ground.Spot(176.5f, 13f, leftHanded); n = "keeper"; }
				m.Home = p;
				if (m.T != null) { m.A.PlaceAt(p, ground.Striker); m.A.LookPoint = ground.Striker + Vector3.up; m.A.HoldNow(m.Keeper ? Posture.HalfUp : Idle(i)); }
				Spots.Add(p); Names.Add(n);
			}
			// the bowler fields off his own bowling
			Spots.Add(bowlerEnd + ground.Forward * 2.5f); Names.Add("bowler");
			taken = false; ball = null; bowlerEndAt = bowlerEnd;
		}

		private static Posture Idle(int i) => i % 3 == 0 ? Posture.HandsOnHips : Posture.Stand;
		private bool standingUp, taken;
		private Transform ball;
		private Vector3 bowlerEndAt;

		/// <summary>The bowler is on his way: the ring walks in a few steps and gets down, the keeper crouches.</summary>
		public void WalkIn()
		{
			for (int i = 0; i < men.Count; i++)
			{
				var m = men[i];
				if (m.T == null) continue;
				float d = FieldSim.Flat(m.Home - ground.Striker);
				if (m.Keeper) m.A.Hold(Posture.Crouch, 0.8f);
				else if (d > 18f) { Spots[i] = m.Home + (ground.Striker - m.Home).normalized * 2.2f; m.A.MoveTo(Spots[i], 2.6f); }
				else m.A.Hold(Posture.Watching, 0.7f);
			}
		}

		/// <summary>The ball is in the air: everybody ready.</summary>
		public void Released(Transform live)
		{
			ball = live; taken = false;
			foreach (var m in men)
			{
				if (m.T == null) continue;
				m.A.LookAt = live;
				if (m.Keeper) m.A.Hold(standingUp ? Posture.Crouch : Posture.HalfUp, 0.35f); else m.A.Hold(Posture.Ready, 0.3f);
			}
		}

		/// <summary>Every frame while the ball is on its way to the batter: the keeper moves with its line and gloves it. True when he has it.</summary>
		public bool KeeperTakes(Vector3 p, Vector3 velocity)
		{
			var k = men.Count > 0 ? men[men.Count - 1] : null;
			if (k == null || k.T == null || !k.T.gameObject.activeSelf || taken) return false;
			Vector3 gap = k.T.position - p; float ahead = Vector3.Dot(gap, ground.Forward), v = Mathf.Max(3f, Vector3.Dot(velocity, ground.Forward));
			float t = ahead / v;
			if (t < 0.6f && t > 0f && Vector3.Dot(p - ground.Striker, ground.Forward) > -2.2f)
			{
				float room = Vector3.Dot(p - ground.Striker, ground.Forward) > -1.3f ? 1.6f : 0.15f; // he does not commit before the ball has passed the bat
				float side = Mathf.Clamp(Vector3.Dot(p + velocity * t - k.Home, ground.Right), -room, room);
				k.T.position = Vector3.MoveTowards(k.T.position, k.Home + ground.Right * side, 3.2f * Time.deltaTime);
				Vector3 at = p + velocity * t + Vector3.down * (4.9f * t * t); at.y = Mathf.Clamp(at.y, ground.Y + 0.12f, ground.Y + 2f);
				k.A.HandsTo = at - ground.Forward * 0.2f;
				k.A.Hold(at.y - ground.Y > 0.95f ? Posture.CatchLow : at.y - ground.Y > 0.45f ? Posture.HalfUp : Posture.Crouch, 0.22f);
			}
			if (ahead < 0.42f && ahead > -1.5f) { taken = true; k.A.HandsTo = null; k.A.Hold(Posture.CatchLow, 0.35f); return true; }
			return false;
		}
		public Transform Keeper => men.Count > 0 ? men[men.Count - 1].T : null;
		public Transform ManAt(int i) => i >= 0 && i < men.Count ? men[i].T : null;

		/// <summary>Sends the chosen fielder to the ball and the nearest others towards it.</summary>
		public void React(PlayOutcome o, Transform hit)
		{
			ball = hit;
			for (int i = 0; i < men.Count; i++)
			{
				var m = men[i];
				if (m.T == null) continue;
				m.A.LookAt = hit; m.A.HandsTo = null;
				Vector3 here = m.T.position;
				float d = FieldSim.Flat(o.FieldPoint - here);
				Vector3 goal = o.FieldPoint; goal.y = ground.Y;
				Vector3 way = goal - here; way.y = 0f;
				if (o.Fielder == i)
				{
					float reach = o.Caught ? 0.38f : 0.45f, wait = 0.18f;
					if (d > reach + 0.1f) StartCoroutine(Go(m, wait, here + way * ((d - reach) / d), Mathf.Max(0.3f, o.FieldTime - wait)));
					else m.A.Face(ground.Striker);
					StartCoroutine(Field(m, o));
				}
				else if (m.Keeper && !o.Four && !o.Six) { if (!standingUp) StartCoroutine(Go(m, 0.35f, ground.Striker + ground.Forward * 1.1f, 2.2f)); else m.A.Hold(Posture.HalfUp, 0.4f); }
				else if (d < 30f) StartCoroutine(Go(m, 0.3f, here + Vector3.ClampMagnitude(way, d * 0.5f), Mathf.Max(1.2f, d * 0.5f / 5.2f)));
				else { m.A.Hold(Idle(i), 1.2f); m.A.Face(o.FieldPoint); }
			}
		}

		private System.Collections.IEnumerator Go(Man m, float wait, Vector3 to, float seconds)
		{
			for (float t = 0f; t < wait; t += Time.deltaTime) yield return null;
			if (m.T != null) m.A.MoveTo(to, seconds);
		}

		/// <summary>Catch with both hands, or pick up, look, and throw.</summary>
		private System.Collections.IEnumerator Field(Man m, PlayOutcome o)
		{
			float t0 = Time.time, lead = 0.32f;
			while (Time.time - t0 < o.FieldTime - lead) yield return null;
			if (m.T == null) yield break;
			bool low = o.FieldPoint.y - ground.Y < 0.5f;
			m.A.Hold(o.Caught ? (low ? Posture.HalfUp : Posture.CatchLow) : low ? Posture.PickUp : Posture.CatchLow, 0.28f);
			m.A.HandsTo = o.FieldPoint;
			while (Time.time - t0 < o.FieldTime) yield return null;
			if (m.T == null) yield break;
			m.A.HandsTo = null;
			if (o.Caught)
			{
				m.A.LookAt = null; m.A.LookPoint = ground.Striker + Vector3.up;
				m.A.Do((0f, Posture.CatchLow, 0.2f), (0.55f, Posture.ArmsUp, 0.35f), (2.4f, Posture.HandsOnHips, 0.5f));
				foreach (var other in men) if (other != m && other.T != null && FieldSim.Flat(other.T.position - m.T.position) < 40f) { other.A.Hold(Posture.ArmsUp, 0.5f); }
				yield break;
			}
			m.A.Stop(); m.A.Face(o.ThrowTo);
			m.A.Do((0f, Posture.PickUp, 0.05f), (0.12f, Posture.ThrowBack, 0.3f), (FieldSim.PickUpTime - 0.06f, Posture.ThrowOut, 0.13f), (FieldSim.PickUpTime + 0.45f, Posture.Stand, 0.5f));
		}

		/// <summary>The palm of this man's throwing hand.</summary>
		public Vector3 HandOf(int i, Vector3 fallback)
		{
			var m = i >= 0 && i < men.Count ? men[i] : null;
			return m == null || m.T == null || m.A.RightHand == null ? fallback : m.A.RightHand.position + (m.A.RightHand.position - m.A.RightHand.parent.position).normalized * 0.09f;
		}
		public Vector3 KeeperHand(Vector3 fallback) => HandOf(men.Count - 1, fallback);

		public void Appeal() { foreach (var m in men) if (m.T != null && FieldSim.Flat(m.T.position - ground.Striker) < 34f) { m.A.Face(bowlerEndAt); m.A.Hold(Posture.ArmsUp, 0.45f); } }
		/// <summary>The keeper stands over the stumps for the throw.</summary>
		public void KeeperWaits(Vector3 at, float seconds)
		{
			var k = men.Count > 0 ? men[men.Count - 1] : null;
			if (k == null || k.T == null || seconds < 0.15f) return;
			k.A.HandsTo = at; k.A.Hold(Posture.CatchLow, 0.4f); k.A.Face(at + (ground.Centre - at));
		}

		public void Relax() { for (int i = 0; i < men.Count; i++) if (men[i].T != null) { men[i].A.HandsTo = null; men[i].A.Hold(Idle(i), 1f); } }

		public Vector3 PositionOf(int i) { return i >= 0 && i < men.Count && men[i].T != null ? men[i].T.position : ground.Striker; }

		/// <summary>Nobody is drawn when the camera would look through his head.</summary>
		private void LateUpdate()
		{
			var cam = MatchCamera.Eye;
			if (cam == null || men.Count == 0) return;
			var m = men[men.Count - 1];
			if (m.T == null) return;
			bool hide = FieldSim.Flat(cam.transform.position - m.T.position) < 1.6f;
			if (hide == hidden) return;
			hidden = hide;
			foreach (var r in m.T.GetComponentsInChildren<Renderer>(true)) r.forceRenderingOff = hide;
		}
		private bool hidden;
	}
}
