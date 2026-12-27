// One shader for the whole ground (materials.json from Tools/Blender/out/stadium). Pick the part with the _PART keyword.
Shader "Cricket/Stadium"
{
	Properties
	{
		[KeywordEnum(TRIM, CUTOUT, GROUND, PITCH, SCREEN, WICKET, BLADES, CROWD)] _PART ("Part", Float) = 0
		_BaseMap ("Base", 2D) = "white" {}
		_MaskMap ("Mask", 2D) = "black" {}
		_EmitMap ("Night emission", 2D) = "black" {}
		_DetailMap ("Detail", 2D) = "gray" {}
		_NormalMap ("Normal (R x, G y, B smoothness)", 2D) = "gray" {}
		_Smoothness ("Smoothness", Range(0, 1)) = 0.1
		_Specular ("Specular", Range(0, 1)) = 0.3
		_Tint ("Tint: matches the approved pictures", Vector) = (1, 1, 1, 1)
		_Lit ("Wicket lit", Range(0, 1)) = 0
		_Wind ("Wind", Range(0, 1)) = 0.3
		[Enum(UnityEngine.Rendering.CullMode)] _Cull ("Cull", Float) = 2
	}
	SubShader
	{
		Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Opaque" "Queue" = "Geometry" }
		Cull [_Cull]

		HLSLINCLUDE
		#pragma shader_feature_local _PART_TRIM _PART_CUTOUT _PART_GROUND _PART_PITCH _PART_SCREEN _PART_WICKET _PART_BLADES _PART_CROWD
		#pragma multi_compile_instancing
		#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
		#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

		TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);
		TEXTURE2D(_MaskMap); SAMPLER(sampler_MaskMap);
		TEXTURE2D(_EmitMap); SAMPLER(sampler_EmitMap);
		TEXTURE2D(_DetailMap); SAMPLER(sampler_DetailMap);
		TEXTURE2D(_NormalMap); SAMPLER(sampler_NormalMap);
		CBUFFER_START(UnityPerMaterial)
			float4 _BaseMap_ST;
			half4 _Tint;
			half _Smoothness, _Specular, _Lit, _Wind, _Cull, _PART;
		CBUFFER_END
		float4x4 _StadiumWorldToLocal; // metres, origin at the middle of the pitch, +z along it
		half _StadiumNight;            // 0 day, 1 night
		float _CrowdMood;              // 0 seated .. 1 everyone cheering
		float4 _CrowdWave;             // xz = where the ball went, w = when (Time.time)
		float _CrowdTime;

		struct Attributes
		{
			float4 pos : POSITION; float3 nrm : NORMAL; float4 tan : TANGENT; float2 uv : TEXCOORD0; float2 uv2 : TEXCOORD1; half4 col : COLOR;
			UNITY_VERTEX_INPUT_INSTANCE_ID
		};
		struct Varyings
		{
			float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float3 world : TEXCOORD1; half3 nrm : TEXCOORD2; float3 local : TEXCOORD3; half4 col : COLOR; half fog : TEXCOORD4;
			#if defined(_PART_PITCH)
			half4 tan : TEXCOORD5;
			#endif
			UNITY_VERTEX_OUTPUT_STEREO
		};

		// Which of the ten poses this person shows now: 0-1 sit, 2-3 clap, 4 rise, 5-6 cheer, 7-8 wave, 9 stand and clap
		float CrowdFrame(float phase, float3 local)
		{
			float t = _CrowdTime + phase * 37.0;
			float since = _CrowdTime - _CrowdWave.w - distance(local.xz, _CrowdWave.xz) / 45.0 - phase * 0.5;
			float keen = frac(phase * 7.31);
			if (since > 0 && since < 3.5 + keen * 3.0)
				return since < 0.18 ? 4 : 5 + floor(frac(t * 2.6) * 2) + (keen > 0.6 ? 2 : 0);
			float beat = frac(t * 0.07 + phase);
			if (beat < 0.10 + _CrowdMood * 0.5) return 2 + floor(frac(t * 4.0) * 2);
			if (_CrowdMood > 0.6 && keen > 0.75) return 9;
			return floor(frac(t * 0.21) * 2);
		}

		Varyings Vert(Attributes v)
		{
			Varyings o = (Varyings)0;
			UNITY_SETUP_INSTANCE_ID(v); UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
			o.world = TransformObjectToWorld(v.pos.xyz);
			o.local = mul(_StadiumWorldToLocal, float4(o.world, 1)).xyz;
			o.nrm = TransformObjectToWorldNormal(v.nrm);
			o.uv = TRANSFORM_TEX(v.uv, _BaseMap);
			o.col = v.col;
			#if defined(_PART_CROWD)
				float cell = floor(v.uv2.x + 0.5), person = floor(cell / 10.0);
				float now = person * 10.0 + CrowdFrame(v.uv2.y, o.local);
				float2 a = float2(fmod(cell, 16.0), floor(cell / 16.0)), b = float2(fmod(now, 16.0), floor(now / 16.0));
				o.uv = v.uv + float2(b.x - a.x, a.y - b.y) / float2(16.0, 24.0);
			#elif defined(_PART_BLADES)
				o.world.xz += sin(_Time.y * 1.7 + o.local.xz * 0.9) * 0.006 * _Wind * saturate(v.pos.y * 40.0);
				o.uv = o.local.xz / 200.0 + 0.5;
				o.nrm = half3(0, 1, 0);
			#elif defined(_PART_PITCH)
				o.tan = half4(TransformObjectToWorldDir(v.tan.xyz), v.tan.w);
			#endif
			o.pos = TransformWorldToHClip(o.world);
			o.fog = ComputeFogFactor(o.pos.z);
			return o;
		}

		half4 Base(Varyings i)
		{
			half4 c = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv);
			#if defined(_PART_CUTOUT) || defined(_PART_CROWD)
				clip(c.a - 0.4);
			#endif
			return c;
		}

		half Noise(float2 p)
		{
			float2 f = frac(p), n = p - f; f = f * f * (3 - 2 * f);
			float4 h = frac(sin(float4(dot(n, float2(127.1, 311.7)), dot(n + float2(1, 0), float2(127.1, 311.7)), dot(n + float2(0, 1), float2(127.1, 311.7)), dot(n + 1, float2(127.1, 311.7)))) * 43758.5);
			return lerp(lerp(h.x, h.y, f.x), lerp(h.z, h.w, f.x), f.y);
		}

		// Dry, trodden turf round the pitch and at both ends (metres on the ground)
		half Worn(float2 p)
		{
			float2 a = abs(p);
			half n = Noise(p * 1.1) * 0.6 + Noise(p * 4.3) * 0.4;
			half beside = saturate(1 - (a.x - 1.5) / 1.9) * step(a.y, 13.5);
			half ends = saturate(1.15 - length(float2(a.x / 2.6, (a.y - 12.2) / 3.6)));
			half path = saturate(1 - a.x / 1.7) * saturate((22 - a.y) / 8) * step(10, a.y) * 0.75;
			return saturate((max(max(beside * 0.75, ends), path) - n * 0.75) * 2.2) * 0.8;
		}

		// Light and dark mowing bands: they flip with the side you look from
		half Bands(float3 local, half viewZ)
		{
			return 1 + 0.19 * clamp(3.2 * cos((local.x + (Noise(local.xz * 0.35) - 0.5) * 1.1) * 3.14159 / 5.6), -1, 1) * viewZ;
		}
		ENDHLSL

		Pass
		{
			Name "ForwardLit"
			Tags { "LightMode" = "UniversalForward" }
			HLSLPROGRAM
			#pragma target 3.0
			#pragma vertex Vert
			#pragma fragment Frag
			#pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
			#pragma multi_compile _ _ADDITIONAL_LIGHTS
			#pragma multi_compile_fragment _ _SHADOWS_SOFT
			#pragma multi_compile _ _CLUSTER_LIGHT_LOOP
			#pragma multi_compile_fog

			void One(Light l, half3 n, half3 view, half3 base, half smooth, half spec, half through, half shadowed, half reach, inout half3 sum)
			{
				half nl = dot(n, l.direction);
				half3 c = l.color * (l.distanceAttenuation * lerp(1, l.shadowAttenuation, shadowed)) * reach;
				half diff = saturate(nl) + through * saturate(-nl) * 0.6;
				half3 h = SafeNormalize(l.direction + view);
				half p = exp2(1 + 9 * smooth);
				half s = pow(saturate(dot(n, h)), p) * (p + 2) * 0.04 * spec * saturate(nl);
				sum += c * (base * diff + s);
			}

			half4 Frag(Varyings i, FRONT_FACE_TYPE face : FRONT_FACE_SEMANTIC) : SV_Target
			{
				half4 tex = Base(i);
				half3 base = tex.rgb, emission = 0;
				half3 view = GetWorldSpaceNormalizeViewDir(i.world);
				half3 n = normalize(i.nrm) * IS_FRONT_VFACE(face, 1, -1);
				half smooth = _Smoothness, spec = _Specular, through = 0;
				half viewZ = mul((float3x3)_StadiumWorldToLocal, view).z;

				#if defined(_PART_TRIM)
					half4 mask = SAMPLE_TEXTURE2D(_MaskMap, sampler_MaskMap, i.uv);
					smooth = mask.a; spec = lerp(0.3, 1.0, mask.r);
					emission = SAMPLE_TEXTURE2D(_EmitMap, sampler_EmitMap, i.uv).rgb * 6.0 * _StadiumNight;
				#elif defined(_PART_CUTOUT)
					through = 0.5; emission = base * 0.1 * (1 - _StadiumNight);
				#elif defined(_PART_GROUND)
					float2 g = i.local.xz;
					half far = saturate(distance(GetCameraPositionWS(), i.world) / 60.0);
					half3 d1 = SAMPLE_TEXTURE2D(_DetailMap, sampler_DetailMap, g * 0.45).rgb * 3.6, d2 = SAMPLE_TEXTURE2D(_DetailMap, sampler_DetailMap, g * 1.63).rgb * 4.4;
					half worn = Worn(g);
					base = lerp(base, half3(0.36, 0.265, 0.125) * 0.62, worn);
					base *= d1 * lerp(d2, 1, far * 0.5) * lerp(Bands(i.local, viewZ), 1, worn);
				#elif defined(_PART_PITCH)
					half4 nm = SAMPLE_TEXTURE2D(_NormalMap, sampler_NormalMap, i.uv);
					half3 t; t.xy = nm.xy * 2 - 1; t.z = sqrt(saturate(1 - dot(t.xy, t.xy)));
					half3 tw = normalize(i.tan.xyz), bw = cross(n, tw) * i.tan.w;
					n = normalize(t.x * tw + t.y * bw + t.z * n); smooth = nm.b * 0.6;
					base *= lerp(1, SAMPLE_TEXTURE2D(_DetailMap, sampler_DetailMap, i.local.xz * 2.3).rgb * 2.0, 0.8);
					// played on: brown where the bowlers land and the batters stand, scuffed down the middle, dirt over the edges
					float2 q = abs(i.local.xz);
					half g1 = Noise(i.local.xz * 2.1), g2 = Noise(i.local.xz * 7.7 + 9), g3 = Noise(i.local.xz * float2(26, 9));
					half feet = saturate(1.2 - length(float2((q.x - 0.5) / 0.62, (q.y - 8.5) / 1.15)));
					half stand = saturate(1.1 - length(float2(q.x / 0.75, (q.y - 9.3) / 0.8)));
					half good = saturate(1 - abs(q.y - 4.6) / 2.4) * saturate(1.2 - q.x) * 0.5;
					half edge = saturate((q.x - 0.95) / 0.5);
					half scuff = saturate((max(max(feet, stand * 0.8), max(good, edge * 0.8)) * 1.25 - g1 * 0.45 - g2 * 0.4) * 1.9);
					half chalk = saturate((min(base.r, base.b) - 0.62) * 8);
					base *= lerp(half3(0.86, 0.79, 0.70), half3(1, 1, 1), chalk);
					base *= lerp(1, lerp(half3(0.70, 0.60, 0.49), half3(0.52, 0.43, 0.34), g3), scuff * (1 - chalk * 0.65));
				#elif defined(_PART_SCREEN)
					emission = base * lerp(1.2, 2.2, _StadiumNight);
				#elif defined(_PART_WICKET)
					half2 m = SAMPLE_TEXTURE2D(_MaskMap, sampler_MaskMap, i.uv).rg;
					half k = m.r * _Lit; smooth = m.g;
					base *= lerp(1, half3(0.55, 0.012, 0.006), saturate(2.4 * k));
					emission = lerp(half3(1, 0.012, 0.006), half3(1, 0.05, 0.02), pow(m.r, 9)) * 3.2 * k;
				#elif defined(_PART_BLADES)
					half dry = Worn(i.local.xz);
					clip(0.62 - dry);
					base = lerp(half3(0.80, 0.79, 0.74), base * i.col.rgb * 2.5, i.col.a) * Bands(i.local, viewZ);
					base = lerp(base, half3(0.34, 0.28, 0.12), dry);
					through = 0.35;
				#elif defined(_PART_CROWD)
					base *= i.col.rgb * 1.25; through = 0.45;
				#endif

				base *= _Tint.rgb;
				float4 sc = TransformWorldToShadowCoord(i.world);
				Light main = GetMainLight(sc);
				// the towers aim at the field: the stands get less, the town almost nothing
				half from = length(i.local.xz);
				half reach = lerp(1, lerp(1, 0.42, smoothstep(64, 84, from)) * lerp(1, 0.06, smoothstep(104, 122, from)), _StadiumNight);
				half3 sum = 0;
				One(main, n, view, base, smooth, spec, through, 1, reach, sum);
				#if defined(_ADDITIONAL_LIGHTS)
				{
					InputData inputData = (InputData)0;
					inputData.positionWS = i.world;
					inputData.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(i.pos);
					uint count = GetAdditionalLightsCount();
					#if USE_CLUSTER_LIGHT_LOOP
					UNITY_LOOP for (uint lightIndex = 0; lightIndex < min(URP_FP_DIRECTIONAL_LIGHTS_COUNT, MAX_VISIBLE_LIGHTS); lightIndex++)
						One(GetAdditionalLight(lightIndex, i.world), n, view, base, smooth, spec, through, 0, reach, sum);
					#endif
					LIGHT_LOOP_BEGIN(count)
						One(GetAdditionalLight(lightIndex, i.world), n, view, base, smooth, spec, through, 0, reach, sum);
					LIGHT_LOOP_END
				}
				#endif
				sum += base * SampleSH(n);
				#if defined(_PART_TRIM)
					// glass and metal pick up the sky
					half fres = pow(1 - saturate(dot(n, view)), 4);
					sum += GlossyEnvironmentReflection(reflect(-view, n), 1 - smooth, 1) * smooth * smooth * lerp(0.05 + 0.6 * fres, 0.7, mask.r) * lerp(1, base, mask.r);
				#endif
				sum += emission;
				return half4(MixFog(sum, i.fog), 1);
			}
			ENDHLSL
		}

		Pass
		{
			Name "ShadowCaster"
			Tags { "LightMode" = "ShadowCaster" }
			ColorMask 0
			HLSLPROGRAM
			#pragma vertex ShadowVert
			#pragma fragment ShadowFrag
			float3 _LightDirection;
			Varyings ShadowVert(Attributes v)
			{
				Varyings o = Vert(v);
				o.pos = TransformWorldToHClip(ApplyShadowBias(o.world, o.nrm, _LightDirection));
				#if UNITY_REVERSED_Z
				o.pos.z = min(o.pos.z, UNITY_NEAR_CLIP_VALUE);
				#else
				o.pos.z = max(o.pos.z, UNITY_NEAR_CLIP_VALUE);
				#endif
				return o;
			}
			half4 ShadowFrag(Varyings i) : SV_Target { Base(i); return 0; }
			ENDHLSL
		}

		Pass
		{
			Name "DepthOnly"
			Tags { "LightMode" = "DepthOnly" }
			ColorMask R
			HLSLPROGRAM
			#pragma vertex Vert
			#pragma fragment DepthFrag
			half4 DepthFrag(Varyings i) : SV_Target { Base(i); return i.pos.z; }
			ENDHLSL
		}
	}
}
