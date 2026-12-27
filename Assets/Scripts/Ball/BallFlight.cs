using System;
using System.Collections.Generic;
using UnityEngine;
using CricketGame.Gameplay;

namespace CricketGame
{
	/// <summary>
	/// One delivery from the hand to the keeper, worked out in full when the ball is let go and then played back
	/// at the frame rate of the screen. Nothing takes over from anything at the bounce, so the ball never jumps,
	/// and the batter can know exactly when and where it will be.
	/// The forces are in <see cref="DeliveryPhysics"/>.
	/// </summary>
	[DefaultExecutionOrder(-60)]
	public class BallFlight : MonoBehaviour
	{
		public const float Dt = 1f / 240f;

		private readonly List<Vector3> pos = new List<Vector3>(720), vel = new List<Vector3>(720);
		private Action<Vector3, Vector3> onBounce;
		private bool told;

		/// <summary>Seconds of game time since it left the hand.</summary>
		public float Clock { get; private set; }
		public float Duration => (pos.Count - 1) * Dt;
		/// <summary>When and where it pitches.</summary>
		public float BounceAt { get; private set; }
		public Vector3 BouncePoint { get; private set; }
		/// <summary>How high this ball came off the pitch against a normal one (1 = as expected).</summary>
		public float Kick { get; private set; } = 1f;
		/// <summary>When it reaches the stumps, or -1 if it misses them.</summary>
		public float StumpsAt { get; private set; } = -1f;
		/// <summary>Spin in radians a second, for the turning seam.</summary>
		public Vector3 Spin { get; private set; }

		/// <summary>Bowls the ball: <paramref name="speed"/> in speed units, through <paramref name="bounce"/>.</summary>
		public static BallFlight Bowl(GameObject ball, Vector3 release, Vector3 bounce, float speed, DeliveryPhysics.Style style, DeliveryType type, Action<Vector3, Vector3> onBounce)
		{
			var f = ball.GetComponent<BallFlight>(); if (f == null) f = ball.AddComponent<BallFlight>();
			var rb = ball.GetComponent<Rigidbody>();
			if (rb != null) { if (!rb.isKinematic) { rb.linearVelocity = Vector3.zero; rb.angularVelocity = Vector3.zero; } rb.isKinematic = true; rb.interpolation = RigidbodyInterpolation.None; }
			foreach (var c in ball.GetComponentsInChildren<Collider>()) c.enabled = false; // the path knows what it hits
			var old = ball.GetComponent<CricketBallBounce>(); if (old != null) old.enabled = false;
			f.onBounce = onBounce; f.told = false; f.Clock = 0f;
			var plan = DeliveryPhysics.Trajectory(release, bounce, speed, style, type, f.pos, f.vel);
			f.BounceAt = plan.BounceTime; f.Kick = plan.Kick; f.Spin = plan.Spin; f.BouncePoint = f.At(plan.BounceTime);
			f.FindStumps(0);
			f.Clock = Time.deltaTime * 0.6f;             // the hand has moved on since the last picture, and the ball with it
			ball.transform.position = f.At(f.Clock);
			return f;
		}

		public Vector3 At(float t) => Sample(pos, t);
		public Vector3 VelocityAt(float t) => Sample(vel, t);

		private static Vector3 Sample(List<Vector3> l, float t)
		{
			if (l.Count == 0) return Vector3.zero;
			float f = Mathf.Clamp(t / Dt, 0f, l.Count - 1); int i = (int)f;
			return i + 1 < l.Count ? Vector3.Lerp(l[i], l[i + 1], f - i) : l[i];
		}

		/// <summary>When it passes a place this far down the pitch.</summary>
		public float TimeAt(float along)
		{
			var p = Pitch; if (p == null) return Duration;
			for (int i = 1; i < pos.Count; i++)
			{
				float b = p.Along(pos[i]); if (b < along) continue;
				float a = p.Along(pos[i - 1]);
				return (i - 1 + Mathf.InverseLerp(a, b, along)) * Dt;
			}
			return Duration;
		}

		private static PitchGeometry Pitch { get { var s = BowlingSession.Instance; return s != null ? s.Pitch : null; } }

		private void FindStumps(int from)
		{
			StumpsAt = -1f;
			var p = Pitch; if (p == null) return;
			const float ball = 0.036f, half = 0.1143f, tall = 0.711f;
			for (int i = Mathf.Max(1, from); i < pos.Count; i++)
			{
				if (p.Along(pos[i]) < p.Length - ball) continue;
				float side = Mathf.Abs(Vector3.Dot(pos[i] - p.BatsmanEnd, p.Right));
				if (side < (half + ball * 0.8f) * p.Unit && pos[i].y - p.GroundY < (tall + ball * 0.8f) * p.Unit) StumpsAt = i * Dt;
				return;
			}
		}

		/// <summary>Something got in the way: from here on it moves like this.</summary>
		public void Deflect(Vector3 velocity)
		{
			int i = Mathf.Clamp(Mathf.RoundToInt(Clock / Dt), 0, pos.Count - 1); Vector3 at = transform.position;
			pos.RemoveRange(i, pos.Count - i); vel.RemoveRange(i, vel.Count - i);
			DeliveryPhysics.Carry(at, velocity, pos, vel, 1.6f);
			StumpsAt = -1f; Spin *= 0.3f;
		}

		private void Update()
		{
			if (pos.Count == 0 || Time.deltaTime <= 0f) return;
			Clock += Time.deltaTime;
			transform.position = At(Clock);
			if (!told && Clock >= BounceAt) { told = true; onBounce?.Invoke(BouncePoint, VelocityAt(BounceAt + Dt)); }
			if (StumpsAt < 0f || Clock < StumpsAt) return;
			Vector3 hit = At(StumpsAt), v = VelocityAt(StumpsAt); StumpsAt = -1f;
			var w = Wicket(); if (w != null) w.BreakWicket(v, hit);
			transform.position = hit;
			Deflect(new Vector3(v.x, 0f, v.z) * 0.42f + Vector3.up * UnityEngine.Random.Range(0.6f, 2.2f) + Vector3.Cross(Vector3.up, v.normalized) * UnityEngine.Random.Range(-3f, 3f));
		}

		private static WicketBreakingSystem Wicket()
		{
			var p = Pitch; WicketBreakingSystem best = null; float near = 3f;
			foreach (var w in FindObjectsByType<WicketBreakingSystem>())
			{
				float d = PitchGeometry.FlatDistance(w.transform.position, p.BatsmanEnd);
				if (d < near) { near = d; best = w; }
			}
			return best;
		}
	}
}
