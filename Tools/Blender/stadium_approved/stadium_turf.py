"""The mown bands of the ground, shared by the turf and the 3D blades so both always match."""
import math


def stripes(nt, geo, colour):
    """1 + 0.15 * band(x) * view.y: light and dark come from the lean of the blades and swap when seen from the other end."""
    def M(op, a, b=None):
        n = nt.nodes.new("ShaderNodeMath"); n.operation = op
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: nt.links.new(v, n.inputs[i])
        return n.outputs[0]
    sp, si, no = nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeTexNoise")
    nt.links.new(geo.outputs["Position"], sp.inputs[0]); nt.links.new(geo.outputs["Incoming"], si.inputs[0]); nt.links.new(geo.outputs["Position"], no.inputs["Vector"])
    no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = .35, 6
    x = M("ADD", sp.outputs[0], M("MULTIPLY", M("SUBTRACT", no.outputs[0], .5), 1.1))
    band = M("MAXIMUM", M("MINIMUM", M("MULTIPLY", M("COSINE", M("MULTIPLY", x, math.pi / 5.6)), 3.2), 1.0), -1.0)
    fac = M("ADD", M("MULTIPLY", M("MULTIPLY", band, si.outputs[1]), .15), 1.0)
    out = nt.nodes.new("ShaderNodeVectorMath"); out.operation = "SCALE"
    nt.links.new(colour, out.inputs[0]); nt.links.new(fac, out.inputs["Scale"])
    return out.outputs[0]
