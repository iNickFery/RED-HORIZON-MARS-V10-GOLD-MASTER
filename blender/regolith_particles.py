import bpy
import bmesh

def create_regolith_dust_system(scene):
    dust_mesh = bpy.data.meshes.new("RustDustBillowsMesh")
    dust_obj = bpy.data.objects.new("RustDustBillows", dust_mesh)
    scene.collection.objects.link(dust_obj)

    dust_mat = bpy.data.materials.new("HematiteDustBillowVol")
    dust_mat.use_nodes = True
    nt = dust_mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.54, 0.24, 0.12, 1.0)
    vol.inputs["Density"].default_value = 0.65
    vol.inputs["Anisotropy"].default_value = 0.55
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    mod_d = dust_obj.modifiers.new("DustBillowsGN", 'NODES')
    ng_d = bpy.data.node_groups.new("RustDustBillowsGN", 'GeometryNodeTree')
    mod_d.node_group = ng_d
    ng_d.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    ng_d.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')

    inp_d = ng_d.nodes.new("NodeGroupInput")
    out_d = ng_d.nodes.new("NodeGroupOutput")
    m2p = ng_d.nodes.new("GeometryNodeMeshToPoints")
    m2p.inputs["Radius"].default_value = 0.52
    set_m_d = ng_d.nodes.new("GeometryNodeSetMaterial")
    set_m_d.inputs["Material"].default_value = dust_mat
    ng_d.links.new(inp_d.outputs["Geometry"], m2p.inputs["Mesh"])
    ng_d.links.new(m2p.outputs["Points"], set_m_d.inputs["Geometry"])
    ng_d.links.new(set_m_d.outputs["Geometry"], out_d.inputs["Geometry"])

    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.14)
    pebble_mesh = bpy.data.meshes.new("BallisticPebbleProtoMesh")
    bm.to_mesh(pebble_mesh)
    bm.free()
    pebble_mat = bpy.data.materials.new("BallisticGravelMat")
    pebble_mat.use_nodes = True
    pbsdf = pebble_mat.node_tree.nodes.get("Principled BSDF")
    pbsdf.inputs["Base Color"].default_value = (0.14, 0.08, 0.06, 1.0)
    pbsdf.inputs["Roughness"].default_value = 0.88
    pebble_mesh.materials.append(pebble_mat)
    pebble_proto = bpy.data.objects.new("BallisticPebbleProto", pebble_mesh)
    pebble_proto.location = (0.0, 0.0, -500.0)
    scene.collection.objects.link(pebble_proto)

    grav_mesh = bpy.data.meshes.new("RustGravelPointsMesh")
    grav_obj = bpy.data.objects.new("RustGravelCloud", grav_mesh)
    scene.collection.objects.link(grav_obj)

    mod_g = grav_obj.modifiers.new("GravelInstancerGN", 'NODES')
    ng_g = bpy.data.node_groups.new("RustGravelGN", 'GeometryNodeTree')
    mod_g.node_group = ng_g
    ng_g.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    ng_g.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')

    inp_g = ng_g.nodes.new("NodeGroupInput")
    out_g = ng_g.nodes.new("NodeGroupOutput")
    obj_info = ng_g.nodes.new("GeometryNodeObjectInfo")
    obj_info.inputs["Object"].default_value = pebble_proto
    inst_g = ng_g.nodes.new("GeometryNodeInstanceOnPoints")
    ng_g.links.new(inp_g.outputs["Geometry"], inst_g.inputs["Points"])
    ng_g.links.new(obj_info.outputs["Geometry"], inst_g.inputs["Instance"])
    ng_g.links.new(inst_g.outputs["Instances"], out_g.inputs["Geometry"])

    return {"dust": dust_obj, "gravel": grav_obj}


def update_regolith_cloud_for_frame(cloud_dict: dict, dust_map: dict, local_frame: int):
    pts = dust_map.get(local_frame, [])
    dust_verts = []
    grav_verts = []
    for p in pts:
        if p[4] > 0.5:
            grav_verts.append((p[0], p[1], p[2]))
        else:
            dust_verts.append((p[0], p[1], p[2]))

    for key, verts in (("dust", dust_verts), ("gravel", grav_verts)):
        mesh = cloud_dict[key].data
        mesh.clear_geometry()
        if verts:
            mesh.from_pydata(verts, [], [])
            mesh.update()
