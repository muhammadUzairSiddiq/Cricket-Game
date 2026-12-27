using UnityEngine;

namespace CricketGame.Gameplay
{
	/// <summary>One bowler's own bowling action, made by BowlerClipImporter from the Blender export. Lives in Resources/Bowling.</summary>
	public class BowlerAction : ScriptableObject
	{
		public AnimatorOverrideController controller;
		[Tooltip("Seconds from the start of the clip to the ball leaving the hand.")]
		public float releaseTime;
		[Tooltip("Metres from the start of the run-up to the hand at release.")]
		public float releaseAlong;
		[Tooltip("Sideways place of the hand at release, metres to the bowler's right.")]
		public float releaseAcross;
		[Tooltip("Human scale of the skeleton the clip was made on; Unity scales the run with it.")]
		public float humanScale = 1f;
		public bool leftArm;
		[Tooltip("Metres the hips have travelled, over the seconds of the clip.")]
		public AnimationCurve travel = new AnimationCurve();

		public static BowlerAction Load(string id) => string.IsNullOrEmpty(id) ? null : Resources.Load<BowlerAction>("Bowling/" + id);
	}
}
