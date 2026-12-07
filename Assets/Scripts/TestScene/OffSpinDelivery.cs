using UnityEngine;

namespace CricketGame
{
	/// <summary>
	/// Off Spin Delivery - Ball can follow curved or straight path with spin effect
	/// Set enableCurvedPath = false for straight line delivery
	/// Use context menu "Disable Curved Path (Use Straight Line)" to enable straight path
	/// </summary>
	public class OffSpinDelivery : MonoBehaviour
	{
        [Header("Off Spin Settings")]
        [Tooltip("Enable/disable off spin delivery")]
        public bool enableOffSpin = true;
        
        [Header("Post-Bounce Spin Effect")]
        [Tooltip("Enable lateral spin movement AFTER ball bounces on pitch (realistic off spin physics)")]
        public bool enablePostBounceSpinEffect = true;
        
        [Tooltip("Multiplier for lateral spin strength after bounce (POSITIVE = spin right, NEGATIVE = spin left, higher magnitude = more sideways movement)")]
        [Range(-2.0f, 2.0f)]
        public float postBounceSpinStrength = -0.5f; // Negative for off spin (left)

        [Header("Path Settings")]
        [Tooltip("Use PathFollower for guaranteed accuracy (straight path with post-bounce spin)")]
        public bool usePathFollower = true;
        
        [Header("Curved Path Settings")]
        [Tooltip("Enable curved path following (ball follows Bezier curve) - DISABLED for straight line with swing")]
        public bool enableCurvedPath = false; // Changed to false for straight path with swing effect

        [Tooltip("Curve intensity multiplier")]
        public float curveIntensity = 1.0f;

        [Header("Vertical Arc (Elevation)")]
        [Tooltip("Vertical arc added while following the curve (0.5-1.5 for realistic cricket arc)")]
        public float pathArcHeight = 0.8f; // Realistic cricket bowling arc

        [Header("Lateral Bend")]
        [Tooltip("How much of the start→target distance to use for sideways bend. Lower = less spin.")]
        public float bendDistanceScale = 0.10f; // 10% of distance by default

        [Header("Debug")]
        public bool showDebugLogs = true;
        public bool showCurvedPathInScene = false;

        void Start()
        {
            if (showDebugLogs)
            {
            }
        }

        public Vector3 CalculateTrajectory(Vector3 startPos, Vector3 targetPos, float ballSpeed)
        {
            if (!enableOffSpin)
                return targetPos;

            // If curved path is disabled, return straight trajectory
            if (!enableCurvedPath)
            {
                if (showDebugLogs)
                {
                }
                return targetPos;
            }

            // Simple curved path for visual effect (not used for post-bounce spin)
            Vector3 spinTarget = CalculateBezierCurveTarget(startPos, targetPos, 1.0f);

            if (showDebugLogs)
            {
            }

            return spinTarget;
        }

        private Vector3 CalculateBezierCurveTarget(Vector3 startPos, Vector3 targetPos, float spinForce)
        {
            Vector3 direction = (targetPos - startPos).normalized;
            float distance = Vector3.Distance(startPos, targetPos);

            Vector3 midPoint = Vector3.Lerp(startPos, targetPos, 0.5f);
            Vector3 right = Vector3.Cross(direction, Vector3.up).normalized; // right relative to path
            float lateralMeters = spinForce * curveIntensity * (distance * bendDistanceScale);
            Vector3 controlPoint = midPoint + right * lateralMeters;

            return CalculateBezierPoint(startPos, controlPoint, targetPos, 0.8f);
        }

        private Vector3 CalculateBezierPoint(Vector3 p0, Vector3 p1, Vector3 p2, float t)
        {
            float u = 1 - t;
            float tt = t * t;
            float uu = u * u;
            float uuu = uu * u;
            float ttt = tt * t;

            Vector3 p = uuu * p0;
            p += 3 * uu * t * p1;
            p += 3 * u * tt * p2;
            p += ttt * p2;

            return p;
        }

        public Vector3 GetCurvedPathPoint(Vector3 startPos, Vector3 targetPos, float ballSpeed, float t)
        {
            if (!enableOffSpin || !enableCurvedPath)
                return Vector3.Lerp(startPos, targetPos, t);

            // Simple curved path calculation
            Vector3 dir = (targetPos - startPos).normalized;
            Vector3 right = Vector3.Cross(dir, Vector3.up).normalized;
            float distance = Vector3.Distance(startPos, targetPos);
            float lateralMeters = curveIntensity * (distance * bendDistanceScale);
            Vector3 controlPoint = Vector3.Lerp(startPos, targetPos, 0.5f) + right * lateralMeters;

            return CalculateBezierPoint(startPos, controlPoint, targetPos, t);
        }

        public Vector3[] GetCurvedPathPoints(Vector3 startPos, Vector3 targetPos, float ballSpeed, int segments = 30)
        {
            // Off Spin delivery uses perfectly straight path
            Vector3[] straight = new Vector3[Mathf.Max(2, segments + 1)];
            for (int i = 0; i < straight.Length; i++)
            {
                float t = (float)i / (straight.Length - 1);
                straight[i] = Vector3.Lerp(startPos, targetPos, t);
            }
            
            if (showDebugLogs)
            {

            }
            
            return straight;
        }

        public Vector3 GetDeliveryDirection(Vector3 startPos, Vector3 targetPos, float ballSpeed)
        {
            if (!enableOffSpin)
                return (targetPos - startPos).normalized;

            // Always return straight direction (post-bounce spin handles lateral movement)
            Vector3 straightDirection = (targetPos - startPos).normalized;
            if (showDebugLogs)
            {
            }
            return straightDirection;
        }

        /// <summary>
        /// Check if path follower is enabled
        /// </summary>
        public bool IsCurvedPathEnabled()
        {
            return enableOffSpin && usePathFollower;
        }

        public void ResetDelivery()
        {
            if (showDebugLogs)
            {
            }
        }

        public string GetDeliveryInfo()
        {
            string pathInfo = enableCurvedPath ? "Curved path" : "Straight path";
            string spinInfo = "";
            
            if (enablePostBounceSpinEffect)
            {
                if (postBounceSpinStrength > 0)
                    spinInfo = " with post-bounce spin RIGHT (Leg Spin)";
                else if (postBounceSpinStrength < 0)
                    spinInfo = " with post-bounce spin LEFT (Off Spin)";
                else
                    spinInfo = " with no post-bounce spin";
            }
            
            return $"Off Spin Delivery - {pathInfo}{spinInfo}";
        }

        public void UpdateSpinStrength(float strength)
        {
            postBounceSpinStrength = Mathf.Clamp(strength, -2.0f, 2.0f);
            
            if (showDebugLogs)
            {
                string direction = strength > 0 ? "RIGHT" : strength < 0 ? "LEFT" : "NONE";
            }
        }

        /// <summary>
        /// Context menu option to force disable curved path for straight line delivery
        /// </summary>
        [ContextMenu("Disable Curved Path (Use Straight Line)")]
        void ForceStraightPath()
        {
            enableCurvedPath = false;

        }
        
        /// <summary>
        /// Context menu option to enable curved path
        /// </summary>
        [ContextMenu("Enable Curved Path")]
        void ForceCurvedPath()
        {
            enableCurvedPath = true;

        }
        
        /// <summary>
        /// Context menu to check current path mode
        /// </summary>
        [ContextMenu("Check Current Path Mode")]
        void CheckPathMode()
        {

            string spinDir = postBounceSpinStrength > 0 ? "RIGHT →" : postBounceSpinStrength < 0 ? "← LEFT" : "NONE";
        }
        
        /// <summary>
        /// Context menu to test off spin configuration
        /// </summary>
        [ContextMenu("Show Complete Off Spin Configuration")]
        void ShowCompleteConfiguration()
        {

            string spinDirectionText = postBounceSpinStrength > 0 ? "RIGHT →" : postBounceSpinStrength < 0 ? "← LEFT" : "NONE";
            string spinTypeText = postBounceSpinStrength > 0 ? "Leg Spin (away from batsman)" : postBounceSpinStrength < 0 ? "Off Spin (towards batsman)" : "No Spin";

        }

        void OnDrawGizmos()
        {
            if (!showCurvedPathInScene || !enableOffSpin || !enableCurvedPath)
                return;

            BowlingController bowlingController = FindFirstObjectByType<BowlingController>();
            if (bowlingController == null)
                return;

            Transform ballSpawnPoint = null;
            Transform target = null;
            var spawnPointField = typeof(BowlingController).GetField("ballSpawnPoint", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance);
            var targetField = typeof(BowlingController).GetField("target", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance);
            if (spawnPointField != null) ballSpawnPoint = spawnPointField.GetValue(bowlingController) as Transform;
            if (targetField != null) target = targetField.GetValue(bowlingController) as Transform;
            if (ballSpawnPoint == null || target == null) return;

            Vector3 startPos = ballSpawnPoint.position;
            Vector3 targetPos = target.position;
            float ballSpeed = 12f;

            Gizmos.color = Color.magenta; // Different color for off spin visualization
            int segments = 20;
            for (int i = 0; i < segments; i++)
            {
                float t1 = (float)i / segments;
                float t2 = (float)(i + 1) / segments;
                Vector3 point1 = GetCurvedPathPoint(startPos, targetPos, ballSpeed, t1);
                Vector3 point2 = GetCurvedPathPoint(startPos, targetPos, ballSpeed, t2);
                Gizmos.DrawLine(point1, point2);
            }
        }
    }
}

