// The rim round an enemy seen through a sight (see `sight_rim.rs`): drawn
// only inside the sight's window, a rounded rectangle on the screen.

struct Rim {
    color: vec4<f32>,
    // The window's centre (xy) and half its size (zw), in pixels of the view.
    window: vec4<f32>,
    // The radius of its corners, in pixels.
    corner: f32,
};

// The material's bind group (`bevy::pbr::MATERIAL_BIND_GROUP_INDEX`).
@group(3) @binding(0) var<uniform> rim: Rim;

@fragment
fn fragment(@builtin(position) position: vec4<f32>) -> @location(0) vec4<f32> {
    let half = rim.window.zw;
    let corner = min(rim.corner, min(half.x, half.y));
    // Distance outside the rounded rectangle, negative inside it.
    let q = abs(position.xy - rim.window.xy) - half + vec2(corner);
    let outside = length(max(q, vec2(0.0))) + min(max(q.x, q.y), 0.0) - corner;
    let alpha = rim.color.a * (1.0 - smoothstep(-1.0, 1.0, outside));
    if alpha < 0.01 {
        discard;
    }
    return vec4(rim.color.rgb, alpha);
}
