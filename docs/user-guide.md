# User guide

## Create and edit a model

Open the **Sculta** tab in the 3D Viewport sidebar. Choose a template and click **Create**. The parent empty holds the model identity and placement. Move or rotate this root with Blender's object tools. Use the template dimensions to resize the furniture while maintaining board thickness and clearances.

Edit **Parameters** in millimetres, or switch off **Live rebuild** and use **Rebuild**. Each model can store one parameter preset in the file. **Import Parameters** accepts the versioned JSON produced by the export panel and creates a new model.

A rebuild updates parts with the same IDs in place whenever their topology permits. Adding shelves creates new part IDs. Reducing the count removes untouched shelves and detaches shelves with user changes as native objects. Errors and edit-mode deferrals appear above the model actions. The last valid geometry remains visible when an evaluation or topology change fails.

## Edit Sculta-Pipe

Create a **Sculta-Pipe Script** model or load a `.sculta` file, then open the source in Blender's Text Editor. Use a split view with a 3D Viewport and Text Editor to keep both available. **Validate Source** checks the current text. **Run Edited Source** switches a template to a source-driven script after confirmation. Template parameter rebuilds regenerate their source text from the template.

Use named parts such as `Panel = box(1000,500,18,z0=0)`. Source uses millimetres by default and can declare a different Sculta unit. **Save Source** exports the current Text datablock. The example contains two independent solids and materials. [Two-part example](../examples/two_parts.sculta)

## Use Blender materials and modifiers

Assign materials using Blender's Material Properties or choose a Sculta material preset with an active generated part. **Add Offset Geometry Nodes** adds a reusable modifier with a vector offset measured in Blender units. Other Blender modifiers and Geometry Nodes groups remain on the part object as it rebuilds. When a topology change would put vertex-indexed data at risk, the extension reports which part is blocking synchronization.

**Freeze Geometry** pauses engine updates while keeping the source and parameters in the file. **Restore Parametric Model** regenerates from that backup and is subject to the same data protections. **Create Native Mesh Copy** creates independent editable duplicates of the current part meshes with their Blender modifiers. Blender vertex edits cannot be converted back to Sculta-Pipe.

## Export and reopen

The Sculta export panel uses the engine source. Blank **Part ID** exports all named parts in a GLB. STEP, STL, OBJ, 3MF and SVG require a Part ID for multi-part models. Select a part first to prefill the ID. For Blender materials, part placement and evaluated modifier output, use Blender's export tools on the generated objects. STEP represents engine-side B-Rep when available and can contain planar facets for unsupported analytic surfaces.

Save a `.blend` normally. Blender preserves generated geometry, parameters, source and part identities with the engine disconnected. Reconnect and rebuild to continue editing. The design part list reports dimensions and material categories from template data. Its dimensions are for design review.
