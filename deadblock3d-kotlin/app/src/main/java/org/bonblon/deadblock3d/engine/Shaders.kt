package org.bonblon.deadblock3d.engine

/** OpenGL ES 2.0 GLSL shaders for atmospheric pixel-art 3D survival rendering. */
object Shaders {
    const val WORLD_VERTEX_SHADER = """
        #ifdef GL_ES
        precision highp float;
        #endif

        attribute vec3 v_pos;
        attribute vec3 v_normal;
        attribute vec4 v_color;
        attribute vec2 v_uv;

        uniform mat4 u_mvp;
        uniform mat4 u_model;

        varying vec3 f_world_pos;
        varying vec3 f_normal;
        varying vec4 f_color;
        varying vec2 f_uv;

        void main() {
            vec4 wp = u_model * vec4(v_pos, 1.0);
            f_world_pos = wp.xyz;
            f_normal = normalize(v_normal);
            f_color = v_color;
            f_uv = v_uv;
            gl_Position = u_mvp * vec4(v_pos, 1.0);
        }
    """

    const val WORLD_FRAGMENT_SHADER = """
        #ifdef GL_ES
        precision mediump float;
        #endif

        uniform sampler2D u_tex;
        uniform vec3 u_cam_pos;
        uniform vec3 u_sun_dir;
        uniform vec3 u_sun_color;
        uniform vec3 u_ambient_sky;
        uniform vec3 u_ambient_ground;
        uniform vec3 u_fog_color;
        uniform float u_fog_start;
        uniform float u_fog_end;
        uniform float u_alpha;

        uniform vec3 u_flash_pos;
        uniform vec3 u_flash_dir;
        uniform float u_flash_intensity;

        uniform vec3 u_muzzle_pos;
        uniform float u_muzzle_intensity;

        varying vec3 f_world_pos;
        varying vec3 f_normal;
        varying vec4 f_color;
        varying vec2 f_uv;

        void main() {
            vec4 tex = texture2D(u_tex, f_uv);
            vec4 base = tex * f_color;
            base.a *= u_alpha;
            if (base.a < 0.04) discard;

            vec3 n = normalize(f_normal);
            vec3 sun = normalize(u_sun_dir);
            float ndl = max(dot(n, sun), 0.0);

            // Wrapped Lambert for readable shadowed faces on mobile screens
            float wrap = max((dot(n, sun) + 0.25) / 1.25, 0.0);
            float hemi = n.y * 0.5 + 0.5;
            vec3 ambient = mix(u_ambient_ground, u_ambient_sky, hemi);

            vec3 light = ambient + u_sun_color * (wrap * 0.82 + ndl * 0.18);

            // Warm tactical flashlight cone
            if (u_flash_intensity > 0.01) {
                vec3 to_frag = f_world_pos - u_flash_pos;
                float dist = length(to_frag);
                if (dist < 17.0 && dist > 0.1) {
                    vec3 dir = to_frag / dist;
                    float cone = dot(dir, normalize(u_flash_dir));
                    float spot = smoothstep(0.68, 0.94, cone);
                    float atten = clamp(1.0 - dist / 17.0, 0.0, 1.0);
                    atten = atten * atten;
                    float fn = max(dot(n, -dir), 0.25);
                    light += vec3(1.05, 0.92, 0.68) * (spot * atten * fn * u_flash_intensity * 1.45);
                }
            }

            // Dynamic gunfire muzzle flash light
            if (u_muzzle_intensity > 0.01) {
                vec3 mp = u_muzzle_pos - f_world_pos;
                float md = length(mp);
                if (md < 10.0) {
                    float matt = 1.0 - md / 10.0;
                    matt = matt * matt;
                    light += vec3(1.3, 0.78, 0.28) * (matt * u_muzzle_intensity);
                }
            }

            vec3 col = base.rgb * light;

            // Atmospheric distance fog
            float cam_dist = length(f_world_pos - u_cam_pos);
            float fog_t = clamp((cam_dist - u_fog_start) / max(u_fog_end - u_fog_start, 1.0), 0.0, 1.0);
            fog_t = fog_t * fog_t * (3.0 - 2.0 * fog_t);
            col = mix(col, u_fog_color, fog_t);

            // Subtle retro pixel-art color quantization (crisp 32-level stepped palette)
            col = floor(clamp(col, 0.0, 1.0) * 32.0 + 0.5) / 32.0;

            gl_FragColor = vec4(col, base.a);
        }
    """

    const val BLIT_VERTEX_SHADER = """
        attribute vec2 a_pos;
        attribute vec2 a_uv;
        varying vec2 v_uv;
        void main() {
            v_uv = a_uv;
            gl_Position = vec4(a_pos, 0.0, 1.0);
        }
    """

    const val BLIT_FRAGMENT_SHADER = """
        #ifdef GL_ES
        precision mediump float;
        #endif
        uniform sampler2D u_tex;
        varying vec2 v_uv;
        void main() {
            gl_FragColor = texture2D(u_tex, v_uv);
        }
    """
}
