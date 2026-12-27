Shader "Cricket/NightSky"
{
	SubShader
	{
		Tags { "Queue" = "Background" "RenderType" = "Background" "PreviewType" = "Skybox" }
		Cull Off ZWrite Off
		Pass
		{
			HLSLPROGRAM
			#pragma vertex Vert
			#pragma fragment Frag
			#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
			struct V { float4 pos : SV_POSITION; float3 dir : TEXCOORD0; };
			V Vert(float4 p : POSITION) { V o; o.pos = TransformObjectToHClip(p.xyz); o.dir = p.xyz; return o; }
			half4 Frag(V i) : SV_Target
			{
				half s = max(0, normalize(i.dir).y); // town glow at the horizon, deep blue above
				half3 c = lerp(half3(0.05, 0.04, 0.04), half3(0.022, 0.024, 0.036), saturate(s / 0.07));
				c = lerp(c, half3(0.006, 0.009, 0.022), saturate((s - 0.07) / 0.18));
				c = lerp(c, half3(0.0022, 0.004, 0.0125), saturate((s - 0.25) / 0.5));
				float n = frac(sin(dot(i.pos.xy, float2(12.99, 78.23))) * 43758.5);
				return half4(max(0, c * 0.4 + (n - 0.5) / 500.0), 1);
			}
			ENDHLSL
		}
	}
}
