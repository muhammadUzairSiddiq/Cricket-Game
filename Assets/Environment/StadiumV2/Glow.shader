Shader "Cricket/Glow"
{
	Properties { _MainTex ("Glow", 2D) = "black" {} [HDR] _Color ("Colour", Color) = (1,1,1,1) }
	SubShader
	{
		Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Transparent" "RenderType" = "Transparent" }
		Blend One One ZWrite Off Cull Off
		Pass
		{
			HLSLPROGRAM
			#pragma vertex Vert
			#pragma fragment Frag
			#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
			TEXTURE2D(_MainTex); SAMPLER(sampler_MainTex);
			CBUFFER_START(UnityPerMaterial) float4 _MainTex_ST; half4 _Color; CBUFFER_END
			struct V { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; };
			V Vert(float4 p : POSITION, float2 uv : TEXCOORD0) { V o; o.pos = TransformObjectToHClip(p.xyz); o.uv = uv; return o; }
			half4 Frag(V i) : SV_Target { half g = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, i.uv).r; return half4(_Color.rgb * g, 0); }
			ENDHLSL
		}
	}
}
