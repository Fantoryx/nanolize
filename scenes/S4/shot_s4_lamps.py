"""Warm return from the inner frost of RED's two headlamp panes."""
import numpy as np


def _irradiance(grilles, pane):
    """Integrate the actual glowing surfaces over the back of each pane.

    Millimetres in the lamp frame. Use the emitter normals, temperature
    marks and copper backing of the original lamp. The finite radius in
    the near field accounts for spreading in the etched coating. All parts
    of an optic move together and the filaments have reached full power by
    this shot, so both fields can live on the mesh.
    """
    mesh = grilles.data
    coords = np.empty(3 * len(mesh.vertices), dtype='f')
    mesh.vertices.foreach_get('co', coords)
    coords = coords.reshape((-1, 3)) * 1000

    def polygons(material):
        slot = mesh.materials.find(material)
        return [p for p in mesh.polygons if p.material_index == slot]

    edge = mesh.attributes['RED_Edge'].data
    heat = mesh.attributes['RED_Heat'].data
    ids = np.array(sorted({i for p in polygons(pane.name)
                           for i in p.vertices if edge[i].value < .5}))
    samples = coords[ids]

    def source(name, radius):
        faces = polygons(name)
        pos = np.array([p.center for p in faces], 'f') * 1000
        normal = np.array([p.normal for p in faces], 'f')
        area = np.array([p.area for p in faces], 'f') * 1e6
        t = np.array([sum(heat[k].value for k in p.vertices) / len(p.vertices)
                      for p in faces], 'f')
        # Cooler at the ends of the tube, hotter on the inner turns.
        power = (1. - .61*t if name == 'RED_EMIT_Emitter' else .105 + .895*t) * area
        energy = np.zeros(len(samples), dtype='f')
        for sign in (-1, 1):
            window = samples[:, 1] * sign > 0
            emitters = pos[:, 1] * sign > 0
            loc = samples[window]
            p, n, w = pos[emitters], normal[emitters], power[emitters]

            def integrate(factor):
                # Two projected areas over squared distance. The small
                # rolled pane is nearly flat, its rear normal is -X.
                for i in range(0, len(p), 128):
                    v = loc[:, None, :] - p[i:i+128]
                    dist2 = (v*v).sum(axis=2) + radius**2
                    dot = np.maximum((v*n[i:i+128]).sum(axis=2), 0.)
                    field = w[i:i+128] * v[:, :, 0] * dot / (dist2*dist2)
                    energy[window] += factor * field.sum(axis=1)

            integrate(1.)
            # First reflection in the stamped plate at x = 127 mm.
            p[:, 0] = 2*127. - p[:, 0]
            n[:, 0] *= -1.
            integrate(.56)
        return energy / energy.max()

    tube = source('RED_EMIT_Emitter', 4.6)
    turns = source('RED_EMIT_Sodium', 5.1)
    flux = .529*tube + .471*turns
    flux = (flux / flux.max()) ** .403

    def attribute(name, values):
        field = np.zeros(len(coords), 'f')
        field[ids] = values
        attr = mesh.attributes.get(name) or mesh.attributes.new(name, 'FLOAT', 'POINT')
        attr.data.foreach_set('value', field)
        return name

    return attribute('S4_Cathode flux', flux), attribute('S4_Hotter tube', tube)


def scatter(grilles, pane):
    """Amber filter on the inside only. The outer glass, scores, dirt
    and steel wire stay in front of the scatter and the two real sources.
    """
    nt = pane.node_tree
    glass = nt.nodes['Principled BSDF']
    link = nt.links.new

    def node(kind, x, y, label):
        n = nt.nodes.new('ShaderNode' + kind)
        n.location = (x, y)
        n.label = label
        return n

    # Coat only the inner face of the window. Preserve the dirt map and
    # the colour of the reflection in the outer glass.
    side = node('Attribute', -1330, -2260, 'Outside of pane')
    side.attribute_name = 'RED_Edge'
    amber = node('MixRGB', -1090, -2260, 'Amber filter')
    amber.inputs[1].default_value = (1., .554, .011, 1.)
    amber.inputs[2].default_value = (1., 1., 1., 1.)
    link(side.outputs['Fac'], amber.inputs[0])
    film = node('MixRGB', -395, -2260, 'Tint through the dust')
    film.blend_type = 'MULTIPLY'
    film.inputs[0].default_value = 1.
    base = glass.inputs['Base Color']
    link(base.links[0].from_socket, film.inputs[1])
    link(amber.outputs[0], film.inputs[2])
    link(film.outputs[0], base)

    # As the face tips back the light travels through more of the frost.
    # The brighter, paler core still moves behind the glass by parallax.
    spread = node('Attribute', -1310, -1400, 'Combined irradiance')
    hot = node('Attribute', -810, -1360, 'Tube irradiance')
    spread.attribute_name, hot.attribute_name = _irradiance(grilles, pane)
    incidence = node('LayerWeight', -1310, -1840, 'Obliquity')
    incidence.inputs['Blend'].default_value = .5
    path = node('Math', -1090, -1460, 'Path in the frost')
    path.operation = 'MULTIPLY_ADD'
    link(incidence.outputs['Facing'], path.inputs[0])
    path.inputs[1].default_value = 3.27
    path.inputs[2].default_value = 1.02
    intensity = node('Math', -395, -1160, 'Diffuse glow')
    intensity.operation = 'MULTIPLY'
    link(spread.outputs['Fac'], intensity.inputs[0])
    link(path.outputs[0], intensity.inputs[1])
    link(intensity.outputs[0], glass.inputs['Emission Strength'])

    # Near the normal the deeper copper contributes more of the colour.
    amount = node('MapRange', -1090, -1770, 'Grazing return')
    amount.inputs['From Min'].default_value = .10
    amount.inputs['From Max'].default_value = .44
    link(incidence.outputs['Facing'], amount.inputs[0])
    rim = node('MixRGB', -810, -1770, 'Warm return from the cup')
    rim.inputs[1].default_value = (1., .075, 0., 1.)
    rim.inputs[2].default_value = (1., .202, 0., 1.)
    link(amount.outputs[0], rim.inputs[0])
    tint = node('MixRGB', -395, -1580, 'Hotter near the tube')
    tint.inputs[2].default_value = (1., .263, 0., 1.)
    link(hot.outputs['Fac'], tint.inputs[0])
    link(rim.outputs[0], tint.inputs[1])
    link(tint.outputs[0], glass.inputs['Emission Color'])
    pane.cycles.emission_sampling = 'NONE'
