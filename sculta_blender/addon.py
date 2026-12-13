"""Blender registration, model lifecycle and native viewport panels."""

import atexit
import json
import re
from pathlib import Path
from uuid import uuid4

import bpy
from bpy.app.handlers import persistent
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)
from bpy_extras.io_utils import ExportHelper, ImportHelper

from . import __version__
from .engine.compatibility import DEFAULT_PORT, EXPORTS
from .engine.manager import find_engine, platform_key
from .modeling.templates import TEMPLATES, design_parts, part_records
from .sync.materials import MATERIAL_NAMES, PRESETS, material_for
from .sync.mesh_update import HASH, MODEL_ID, OBJECT_ID, PART_ID, detach, parts_for
from .sync.runtime import ERRORS, Runtime, atomic_write

PACKAGE = __package__
RUNTIME = None
_MUTATING = False
KINDS = [(key, template.label, "") for key, template in TEMPLATES.items()] + [
    ("SCRIPT", "Sculta-Pipe 脚本", "可编辑的 Sculta-Pipe 源码"),
]


def preferences():
    addon = bpy.context.preferences.addons.get(PACKAGE)
    return addon.preferences if addon else None


def configured_port():
    settings = preferences()
    return settings.port if settings else DEFAULT_PORT


def refresh():
    for manager in bpy.data.window_managers:
        for window in manager.windows:
            for area in window.screen.areas:
                if area.type == "VIEW_3D":
                    area.tag_redraw()


def root_of(obj):
    while obj:
        if obj.type == "EMPTY" and obj.get(MODEL_ID):
            return obj
        obj = obj.parent
    return None


def active_root(context):
    root = root_of(context.active_object) or context.scene.sculta_active_model
    if root and root.type == "EMPTY" and root.get(MODEL_ID) and context.scene.objects.get(root.name) == root:
        return root
    return None


def values(root):
    template = TEMPLATES[root.sculta.kind]
    if root.sculta.template_version != template.version:
        raise ValueError(f"未知模板版本 {root.sculta.template_version}，已保留原有几何体")
    return {field.key: getattr(root.sculta, field.key) for field in template.parameters}


def model_source(root, regenerate=False):
    model = root.sculta
    if model.schema != 1:
        raise ValueError(f"不支持模型数据版本 {model.schema}，已保留原有几何体")
    if model.kind in TEMPLATES:
        code, roles = part_records(model.kind, values(root))
        if regenerate:
            if model.source is None:
                model.source = new_text(root.name)
            if model.source.as_string() != code:
                model.source.clear()
                model.source.write(code)
        return code, roles
    if not model.source:
        raise ValueError("模型缺少 Sculta-Pipe 源码")
    return model.source.as_string(), None


def queue(root, context, immediate=False):
    if not RUNTIME or root.sculta.mode == "NATIVE":
        return
    RUNTIME.invalidate(root[MODEL_ID])
    try:
        code, roles = model_source(root, regenerate=True)
        settings = preferences()
        debounce = 0 if immediate else settings.debounce if settings else 150
        RUNTIME.submit(root, context.scene, {"action": "sync", "code": code, "roles": roles}, debounce)
    except ERRORS as error:
        RUNTIME.status[root[MODEL_ID]] = str(error)
        RUNTIME.log("参数", str(error))


def changed(self, context):
    root = self.id_data
    if _MUTATING or not RUNTIME or not root.get(MODEL_ID):
        return
    if self.live and self.mode != "NATIVE" and context.scene.objects.get(root.name) == root:
        # Keep the in-flight job running so fast drag events only replace the
        # pending revision, avoiding process churn.
        try:
            code, roles = model_source(root, regenerate=True)
            settings = preferences()
            RUNTIME.submit(root, context.scene, {"action": "sync", "code": code, "roles": roles},
                           settings.debounce if settings else 150)
        except ERRORS as error:
            RUNTIME.invalidate(root[MODEL_ID])
            RUNTIME.status[root[MODEL_ID]] = str(error)
    else:
        RUNTIME.invalidate(root[MODEL_ID])
        RUNTIME.status[root[MODEL_ID]] = "参数已修改，请重建模型以应用更改"


class ModelSettings(bpy.types.PropertyGroup):
    schema: IntProperty(default=1, options={"HIDDEN"})
    template_version: IntProperty(default=1, options={"HIDDEN"})
    kind: EnumProperty(name="类型", items=KINDS)
    source: PointerProperty(name="源码", type=bpy.types.Text)
    live: BoolProperty(name="实时重建", default=True, update=changed)
    last_code: StringProperty(options={"HIDDEN"})
    preset: StringProperty(options={"HIDDEN"})
    mode: EnumProperty(name="模式", items=[
        ("PARAMETRIC", "参数化模式", "使用 Sculta 生成基础网格"),
        ("HYBRID", "混合模式", "生成基础网格并保留 Blender 修改器"),
        ("NATIVE", "已冻结的网格", "保留当前几何体以便在 Blender 中编辑"),
    ])


def _add_parameter_fields():
    fields = {}
    for template in TEMPLATES.values():
        for field in template.parameters:
            fields.setdefault(field.key, field)
    for field in fields.values():
        constructor = IntProperty if field.unit == "count" else FloatProperty
        description = "零件数量" if field.unit == "count" else "毫米"
        kwargs = {"precision": 2} if constructor == FloatProperty else {}
        ModelSettings.__annotations__[field.key] = constructor(
            name=field.label, description=description, default=field.default,
            min=field.minimum, max=max(field.maximum, 40) if field.unit == "count" else field.maximum,
            step=field.step, update=changed, **kwargs,
        )


_add_parameter_fields()


class ScultaPreferences(bpy.types.AddonPreferences):
    bl_idname = PACKAGE

    executable: StringProperty(name="引擎程序", subtype="FILE_PATH")
    port: IntProperty(name="本地端口", default=DEFAULT_PORT, min=1024, max=65535)
    debounce: IntProperty(name="重建延迟（毫秒）", default=150, min=0, max=2000)

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "executable")
        layout.prop(self, "port")
        layout.prop(self, "debounce")
        layout.label(text="服务地址 127.0.0.1")


def new_text(label, code=""):
    text = bpy.data.texts.new(f"Sculta · {label}.sculta")
    text.use_fake_user = True
    if code:
        text.write(code)
    return text


def set_values(root, parameters):
    global _MUTATING
    _MUTATING = True
    try:
        for key, value in parameters.items():
            setattr(root.sculta, key, value)
    finally:
        _MUTATING = False


def create_model(context, kind):
    label = {item[0]: item[1] for item in KINDS}[kind]
    root = bpy.data.objects.new(f"Sculta · {label}", None)
    root[MODEL_ID] = uuid4().hex
    root[OBJECT_ID] = uuid4().hex
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.15
    collection = context.collection or context.scene.collection
    collection.objects.link(root)
    root.location = context.scene.cursor.location
    root.sculta.kind = kind
    root.sculta.source = new_text(label, "Body = box(1000,500,750,z0=0)" if kind == "SCRIPT" else "")
    if kind in TEMPLATES:
        set_values(root, TEMPLATES[kind].defaults())
    context.scene.sculta_active_model = root
    root.select_set(True)
    context.view_layer.objects.active = root
    return root


def source_for_export(root):
    return model_source(root)[0]


class SCULTA_OT_engine(bpy.types.Operator):
    bl_idname = "sculta.engine"
    bl_label = "Sculta 引擎"

    action: EnumProperty(name="操作", items=[(key, name, "") for key, name in (
        ("START", "启动引擎"), ("STOP", "停止引擎"), ("RESTART", "重启引擎"),
        ("RECONNECT", "重新连接"), ("LOGS", "查看日志"), ("SETTINGS", "引擎设置"),
    )])

    def execute(self, context):
        settings = preferences()
        executable = bpy.path.abspath(settings.executable) if settings and settings.executable else ""
        try:
            RUNTIME.set_port(configured_port())
            if self.action in ("STOP", "RESTART"):
                RUNTIME.engine.stop()
                RUNTIME.disconnect()
            if self.action in ("START", "RESTART"):
                RUNTIME.engine.start(executable, RUNTIME.port)
                RUNTIME.reconnect()
            if self.action == "RECONNECT":
                RUNTIME.reconnect()
            if self.action == "LOGS":
                log = "\n".join(RUNTIME.entries) + "\n\n" + RUNTIME.engine.log_tail()
                display_text(context, new_text("诊断", log), keep=False)
            if self.action == "SETTINGS":
                bpy.ops.screen.userpref_show()
                context.preferences.active_section = "ADDONS"
        except ERRORS as error:
            RUNTIME.log("引擎错误", str(error))
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        return {"FINISHED"}


class SCULTA_OT_create(bpy.types.Operator):
    bl_idname = "sculta.create"
    bl_label = "创建 Sculta 模型"
    bl_options = {"REGISTER", "UNDO"}

    kind: EnumProperty(name="类型", items=KINDS)

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def execute(self, context):
        root = create_model(context, self.kind)
        queue(root, context, immediate=True)
        return {"FINISHED"}


class SCULTA_OT_select(bpy.types.Operator):
    bl_idname = "sculta.select"
    bl_label = "选择 Sculta 模型"

    model: StringProperty(name="模型")

    def execute(self, context):
        roots = [obj for obj in context.view_layer.objects if obj.type == "EMPTY"
                 and obj.get(MODEL_ID) == self.model]
        if len(roots) != 1 or context.mode != "OBJECT":
            self.report({"ERROR"}, "模型不可用或标识重复，请检查模型并切换到物体模式")
            return {"CANCELLED"}
        context.scene.sculta_active_model = roots[0]
        roots[0].select_set(True)
        context.view_layer.objects.active = roots[0]
        return {"FINISHED"}


def duplicate_model(context, original):
    root = original.copy()
    root[MODEL_ID], root[OBJECT_ID] = uuid4().hex, uuid4().hex
    original.users_collection[0].objects.link(root)
    if original.sculta.source:
        root.sculta.source = new_text(root.name, original.sculta.source.as_string())
    mapping = {original: root}
    originals = parts_for(original)
    for part in originals:
        copy = part.copy()
        copy.data = part.data.copy()
        copy[MODEL_ID], copy[OBJECT_ID] = root[MODEL_ID], uuid4().hex
        for collection in part.users_collection:
            collection.objects.link(copy)
        mapping[part] = copy
    for part in originals:
        mapping[part].parent = mapping.get(part.parent, root)
    context.scene.sculta_active_model = root
    root.select_set(True)
    context.view_layer.objects.active = root


def delete_model(context, root):
    objects = set(parts_for(root)) | {root}
    if any(len([scene for scene in obj.users_scene if scene != context.scene]) for obj in objects):
        raise ValueError("删除前请先解除此模型与其他场景的关联")
    RUNTIME.invalidate(root[MODEL_ID])
    for obj in objects:
        for child in list(obj.children):
            if child not in objects:
                transform = child.matrix_world.copy()
                child.parent = None
                child.matrix_world = transform
    if context.scene.sculta_active_model == root:
        context.scene.sculta_active_model = None
    for obj in objects:
        mesh = obj.data if obj.type == "MESH" else None
        bpy.data.objects.remove(obj, do_unlink=True)
        if mesh and mesh.users == 0:
            bpy.data.meshes.remove(mesh)


def display_text(context, text, keep=True):
    text.use_fake_user = keep
    area = next((area for area in context.screen.areas if area.type == "TEXT_EDITOR"), context.area)
    if area is not None:
        area.type = "TEXT_EDITOR"
        area.spaces.active.text = text


class SCULTA_OT_model(bpy.types.Operator):
    bl_idname = "sculta.model"
    bl_label = "Sculta 模型操作"
    bl_options = {"REGISTER", "UNDO"}

    action: EnumProperty(name="操作", items=[(key, name, "") for key, name in (
        ("REBUILD", "重建几何体"), ("RESET", "重置参数"), ("DUPLICATE", "复制模型"),
        ("DELETE", "删除模型"), ("FREEZE", "冻结几何体"), ("RESTORE", "恢复参数化模型"),
        ("CONVERT", "创建独立网格副本"), ("HYBRID", "切换混合模式"),
        ("OPEN", "打开源码"), ("RUN", "运行源码"), ("VALIDATE", "校验源码"),
        ("SAVE_PRESET", "保存参数预设"), ("LOAD_PRESET", "应用参数预设"),
        ("ERROR_LINE", "跳转到出错行"),
    )])

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and active_root(context) is not None

    def invoke(self, context, event):
        if self.action in ("DELETE", "RESTORE", "RUN"):
            return context.window_manager.invoke_confirm(self, event)
        return self.execute(context)

    def execute(self, context):
        root = active_root(context)
        model = root.sculta
        try:
            self.perform(context, root, model)
        except ERRORS as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        return {"FINISHED"}

    def perform(self, context, root, model):
        action = self.action
        if action == "REBUILD":
            queue(root, context, immediate=True)
        elif action == "RESET":
            set_values(root, TEMPLATES[model.kind].defaults())
            queue(root, context, immediate=True)
        elif action == "DUPLICATE":
            duplicate_model(context, root)
        elif action == "DELETE":
            delete_model(context, root)
        elif action == "FREEZE":
            RUNTIME.invalidate(root[MODEL_ID])
            model.mode = "NATIVE"
        elif action == "RESTORE":
            model.mode = "HYBRID"
            # Force regeneration even if a frozen part's vertices were edited.
            for part in parts_for(root):
                if HASH in part:
                    del part[HASH]
            queue(root, context, immediate=True)
        elif action == "CONVERT":
            for part in parts_for(root):
                obj = part.copy()
                obj.data = part.data.copy()
                root.users_collection[0].objects.link(obj)
                obj.parent = None
                obj.matrix_world = part.matrix_world.copy()
                detach(obj)
                if OBJECT_ID in obj:
                    del obj[OBJECT_ID]
        elif action == "HYBRID":
            model.mode = "PARAMETRIC" if model.mode == "HYBRID" else "HYBRID"
        elif action in ("OPEN", "ERROR_LINE"):
            if model.source is None:
                model.source = new_text(root.name, source_for_export(root))
            display_text(context, model.source)
            if action == "ERROR_LINE":
                message = RUNTIME.status.get(root[MODEL_ID], "")
                line = re.search(r"\b(?:line\s+|L)(\d+)\b", message, re.IGNORECASE)
                if line:
                    model.source.cursor_set(max(0, min(len(model.source.lines), int(line[1])) - 1))
        elif action == "VALIDATE":
            if model.source is None:
                raise ValueError("请先创建或打开模型源码")
            RUNTIME.auxiliary(root, context.scene, {"action": "validate", "code": model.source.as_string()})
        elif action == "RUN":
            if model.mode == "NATIVE" or model.source is None:
                raise ValueError("请先恢复参数化模型并确认模型有源码")
            model.kind = "SCRIPT"
            queue(root, context, immediate=True)
        elif action == "SAVE_PRESET":
            model.preset = json.dumps(values(root), sort_keys=True)
        elif action == "LOAD_PRESET":
            preset = json.loads(model.preset)
            TEMPLATES[model.kind].generate(preset)
            set_values(root, preset)
            queue(root, context, immediate=True)


class SCULTA_OT_import(bpy.types.Operator, ImportHelper):
    bl_idname = "sculta.import_file"
    bl_label = "导入 Sculta 文件"
    bl_options = {"REGISTER", "UNDO"}

    filter_glob: StringProperty(default="*.sculta;*.json", options={"HIDDEN"})
    kind: EnumProperty(name="类型", items=(("SCRIPT", "Sculta-Pipe 脚本", ""), ("PARAMETERS", "参数（JSON）", "")))

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def execute(self, context):
        try:
            with Path(self.filepath).open("rb") as stream:
                raw = stream.read(256 * 1024 + 1)
            if len(raw) > 256 * 1024:
                raise ValueError("文件大小超过 256 KiB")
            source = raw.decode("utf-8")
            if self.kind == "PARAMETERS":
                data = json.loads(source)
                template = TEMPLATES[data["template"]]
                if data["schema"] != 1 or data["template_version"] != template.version:
                    raise ValueError("不支持此参数文件版本")
                template.generate(data["parameters"])
                root = create_model(context, data["template"])
                set_values(root, data["parameters"])
            else:
                root = create_model(context, "SCRIPT")
                root.sculta.source.clear()
                root.sculta.source.write(source)
                self.report({"INFO"}, "已加载脚本，请点击“运行修改后的源码”生成模型。")
                return {"FINISHED"}
            queue(root, context, immediate=True)
        except ERRORS as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        return {"FINISHED"}


class SCULTA_OT_export(bpy.types.Operator, ExportHelper):
    bl_idname = "sculta.export_file"
    bl_label = "导出 Sculta 模型"
    filename_ext = ""

    format: EnumProperty(name="格式", items=[
        *((ext, ext.upper(), "使用引擎导出") for ext in EXPORTS),
        ("sculta", "Sculta-Pipe 源码", "当前模型的源码"),
        ("json", "参数（JSON）", "模板和尺寸"),
        ("bom", "设计零件清单", "设计参考尺寸"),
    ])
    part: StringProperty(name="零件标识", description="导出多零件模型时，除 GLB 外的 CAD 和网格格式都需要指定零件标识")

    @classmethod
    def poll(cls, context):
        return active_root(context) is not None

    def invoke(self, context, event):
        suffix = "json" if self.format == "bom" else self.format
        self.filepath = bpy.path.clean_name(active_root(context).name) + f".{suffix}"
        if self.format in EXPORTS and self.format != "glb" and context.active_object:
            self.part = context.active_object.get(PART_ID, "")
        return ExportHelper.invoke(self, context, event)

    def execute(self, context):
        root = active_root(context)
        model = root.sculta
        target = bpy.path.abspath(self.filepath)
        try:
            if self.format == "sculta":
                text = model.source.as_string() if model.source else source_for_export(root)
                atomic_write(target, text.encode("utf-8"))
            elif self.format in ("json", "bom"):
                parameters = values(root)
                result = (design_parts(model.kind, parameters) if self.format == "bom" else {
                    "schema": model.schema, "template": model.kind,
                    "template_version": model.template_version, "parameters": parameters,
                })
                atomic_write(target, (json.dumps(result, indent=2) + "\n").encode())
            else:
                RUNTIME.auxiliary(root, context.scene, {
                    "action": "export", "code": source_for_export(root), "format": self.format,
                    "part": self.part.strip() or None, "destination": target,
                })
        except ERRORS as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        return {"FINISHED"}


class SCULTA_OT_material(bpy.types.Operator):
    bl_idname = "sculta.material"
    bl_label = "设置 Sculta 材质"
    bl_options = {"REGISTER", "UNDO"}

    preset: EnumProperty(name="材质预设", items=[(key, MATERIAL_NAMES[key], "") for key in PRESETS])

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.type == "MESH" and obj.get(PART_ID) and obj.mode == "OBJECT"

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        obj = context.active_object
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        material = material_for(self.preset)
        if obj.data.materials:
            obj.data.materials[0] = material
        else:
            obj.data.materials.append(material)
        obj["sculta_user_material"] = True
        return {"FINISHED"}


class SCULTA_OT_nodes(bpy.types.Operator):
    bl_idname = "sculta.add_offset_nodes"
    bl_label = "添加几何偏移节点"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return SCULTA_OT_material.poll(context) and active_root(context) is not None

    def execute(self, context):
        from .geometry_nodes import add_offset

        add_offset(context.active_object)
        root = active_root(context)
        if root.sculta.mode != "NATIVE":
            root.sculta.mode = "HYBRID"
        return {"FINISHED"}


class ScultaPanel:
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Sculta 建模"

    @staticmethod
    def action(layout, action, label):
        layout.operator("sculta.model", text=label).action = action


class SCULTA_PT_engine(ScultaPanel, bpy.types.Panel):
    bl_label = "Sculta 引擎"

    def draw(self, context):
        layout = self.layout
        for line in wrap(RUNTIME.connection, 20):
            layout.label(text=line, icon="CHECKMARK" if RUNTIME.connected else "INFO")
        caption = f"插件 {__version__}"
        if RUNTIME.version:
            caption += f" · 引擎 {RUNTIME.version}"
        layout.label(text=caption)
        if RUNTIME.engine.owned:
            layout.label(text=f"插件托管 · 端口 {RUNTIME.engine.port}")
        row = layout.row(align=True)
        for action, label in (("START", "启动"), ("STOP", "停止"), ("RESTART", "重启")):
            button = row.row(align=True)
            button.enabled = RUNTIME.engine.owned == (action != "START")
            button.operator("sculta.engine", text=label).action = action
        row = layout.row(align=True)
        for action, label in (("RECONNECT", "重新连接"), ("SETTINGS", "设置"), ("LOGS", "日志")):
            row.operator("sculta.engine", text=label).action = action


class SCULTA_PT_model(ScultaPanel, bpy.types.Panel):
    bl_label = "建模"

    def draw(self, context):
        layout = self.layout
        row = layout.row(align=True)
        row.prop(context.scene, "sculta_template", text="")
        row.operator("sculta.create", text="创建").kind = context.scene.sculta_template
        root = active_root(context)
        for item in context.scene.objects:
            if item.type == "EMPTY" and item.get(MODEL_ID):
                layout.operator("sculta.select", text=item.name, depress=item == root).model = item[MODEL_ID]
        if root is None:
            return
        model = root.sculta
        layout.label(text=model.bl_rna.properties["mode"].enum_items[model.mode].name)
        status = RUNTIME.status.get(root[MODEL_ID])
        if status:
            for line in wrap(status, 20):
                layout.label(text=line)
        row = layout.row(align=True)
        self.action(row, "DUPLICATE", "复制")
        self.action(row, "DELETE", "删除")
        if model.mode == "NATIVE":
            self.action(layout, "RESTORE", "恢复参数化模型")
        else:
            row = layout.row(align=True)
            self.action(row, "REBUILD", "重建")
            self.action(row, "FREEZE", "冻结")
            self.action(layout, "HYBRID", "切换到混合模式" if model.mode != "HYBRID" else "切换到参数化模式")
        self.action(layout, "CONVERT", "创建独立网格副本")
        if SCULTA_OT_nodes.poll(context):
            layout.operator("sculta.add_offset_nodes")


class SCULTA_PT_parameters(ScultaPanel, bpy.types.Panel):
    bl_label = "参数"

    @classmethod
    def poll(cls, context):
        root = active_root(context)
        return root is not None and root.sculta.kind in TEMPLATES

    def draw(self, context):
        layout = self.layout
        root = active_root(context)
        model = root.sculta
        layout.enabled = model.mode != "NATIVE"
        layout.prop(model, "live")
        for field in TEMPLATES[model.kind].parameters:
            label = f"{field.label}（毫米）" if field.unit == "mm" else field.label
            layout.prop(model, field.key, text=label)
        row = layout.row(align=True)
        self.action(row, "RESET", "重置")
        self.action(row, "SAVE_PRESET", "保存预设")
        if model.preset:
            self.action(row, "LOAD_PRESET", "应用预设")
        layout.operator("sculta.import_file", text="导入参数").kind = "PARAMETERS"
        if SCULTA_OT_material.poll(context):
            layout.operator("sculta.material")


class SCULTA_PT_source(ScultaPanel, bpy.types.Panel):
    bl_label = "Sculta-Pipe 源码"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        layout.operator("sculta.import_file", text="加载脚本").kind = "SCRIPT"
        root = active_root(context)
        if root:
            self.action(layout, "OPEN", "在文本编辑器中打开")
            self.action(layout, "VALIDATE", "校验源码")
            self.action(layout, "RUN", "运行修改后的源码")
            message = RUNTIME.status.get(root[MODEL_ID], "")
            if re.search(r"\b(?:line\s+|L)\d+\b", message, re.IGNORECASE):
                self.action(layout, "ERROR_LINE", "跳转到出错行")
            layout.operator("sculta.export_file", text="保存源码").format = "sculta"


class SCULTA_PT_export(ScultaPanel, bpy.types.Panel):
    bl_label = "导出"
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        return active_root(context) is not None

    def draw(self, context):
        root = active_root(context)
        grid = self.layout.grid_flow(columns=2, align=True)
        for ext in EXPORTS:
            grid.operator("sculta.export_file", text=f"导出 {ext.upper()}").format = ext
        if root.sculta.kind in TEMPLATES:
            self.layout.operator("sculta.export_file", text="参数（JSON）").format = "json"
            self.layout.operator("sculta.export_file", text="设计零件清单（JSON）").format = "bom"


class SCULTA_PT_diagnostics(ScultaPanel, bpy.types.Panel):
    bl_label = "诊断"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        layout = self.layout
        system, arch = platform_key()
        layout.label(text=f"平台 {system} {arch}")
        settings = preferences()
        try:
            path = find_engine(bpy.path.abspath(settings.executable) if settings and settings.executable else "")
            layout.label(text=Path(path).name)
        except ERRORS as error:
            layout.label(text=str(error))
        if RUNTIME.last_timing:
            layout.label(text=f"上次重建耗时 {RUNTIME.last_timing['total_ms']:.1f} 毫秒")
        layout.operator("sculta.engine", text="打开诊断日志").action = "LOGS"


def wrap(text, length):
    import textwrap

    return textwrap.wrap(str(text), width=length)


@persistent
def _invalidate(*_):
    if RUNTIME:
        RUNTIME.invalidate()


def _timer():
    if RUNTIME is None:
        return None
    previous = (RUNTIME.connection, dict(RUNTIME.status))
    interval = RUNTIME.tick()
    if previous != (RUNTIME.connection, RUNTIME.status):
        refresh()
    return interval


def _shutdown():
    global RUNTIME
    if RUNTIME is not None:
        runtime, RUNTIME = RUNTIME, None
        runtime.close()


CLASSES = (
    ModelSettings, ScultaPreferences, SCULTA_OT_engine, SCULTA_OT_create, SCULTA_OT_select,
    SCULTA_OT_model, SCULTA_OT_import, SCULTA_OT_export, SCULTA_OT_material, SCULTA_OT_nodes,
    SCULTA_PT_engine,
    SCULTA_PT_model, SCULTA_PT_parameters, SCULTA_PT_source, SCULTA_PT_export, SCULTA_PT_diagnostics,
)


def _handlers():
    return (bpy.app.handlers.load_pre, bpy.app.handlers.undo_pre, bpy.app.handlers.redo_pre)


def register():
    global RUNTIME
    if bpy.app.version < (5, 2, 0):
        raise RuntimeError("Sculta 需要 Blender 5.2 或更高版本")
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Object.sculta = PointerProperty(type=ModelSettings)
    bpy.types.Scene.sculta_active_model = PointerProperty(type=bpy.types.Object)
    bpy.types.Scene.sculta_template = EnumProperty(name="模板", items=KINDS)
    RUNTIME = Runtime()
    RUNTIME.port_provider = configured_port
    for handlers in _handlers():
        handlers.append(_invalidate)
    bpy.app.timers.register(_timer, persistent=True)
    atexit.register(_shutdown)


def unregister():
    if bpy.app.timers.is_registered(_timer):
        bpy.app.timers.unregister(_timer)
    for handlers in _handlers():
        if _invalidate in handlers:
            handlers.remove(_invalidate)
    atexit.unregister(_shutdown)
    _shutdown()
    del bpy.types.Scene.sculta_template
    del bpy.types.Scene.sculta_active_model
    del bpy.types.Object.sculta
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
