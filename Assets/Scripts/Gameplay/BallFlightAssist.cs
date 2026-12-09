using UnityEngine;

namespace CricketGame
{
	/// <summary>
	/// Keeps the free-flying ball (after the bounce) on real-world physics in the scaled scene:
	/// gravity and air drag scaled by the pitch unit, smooth interpolation and continuous collision so a
	/// fast ball can't tunnel through the stumps.
	/// </summary>
	[RequireComponent(typeof(Rigidbody))]
	public class BallFlightAssist : MonoBehaviour
	{
		private Rigidbody rb;
		private float unit;
		private float dragK;
		private float until;

		public static void Attach(GameObject ball, float seconds = 6f)
		{
			if (ball == null) return;
			var a = ball.GetComponent<BallFlightAssist>();
			if (a == null) a = ball.AddComponent<BallFlightAssist>();
			a.until = Time.time + seconds;
		}

		private void Awake()
		{
			rb = GetComponent<Rigidbody>();
			unit = DeliveryPhysics.Unit;
			dragK = 0.0062f / unit;
			rb.interpolation = RigidbodyInterpolation.Interpolate;
			rb.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative;
		}

		private void FixedUpdate()
		{
			if (Time.time > until)
			{
				Destroy(this);
				return;
			}
			if (rb == null || rb.isKinematic) return;
			// Physics.gravity is 9.81 scene units/s^2; the real value in this scene is 9.81 * unit
			if (rb.useGravity) rb.AddForce(Physics.gravity * (unit - 1f), ForceMode.Acceleration);
			Vector3 v = rb.linearVelocity;
			rb.AddForce(-dragK * v.magnitude * v, ForceMode.Acceleration);
		}
	}
}
