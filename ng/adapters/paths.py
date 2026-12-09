"""NG file references stay inside the configured folders, including through symlinks."""
import ntpath
import os

import folder_paths

FOLDERS = {"input": folder_paths.get_input_directory,
           "output": folder_paths.get_output_directory,
           "temp": folder_paths.get_temp_directory}


def input_path(source):
    if not isinstance(source, str):
        raise ValueError("The file reference must be a name inside ComfyUI's input folder.")
    name = source.strip()
    folder = "input"
    # A media-list drop lands as "name [output]" (or [temp]): ComfyUI's own annotation, resolved in its folder.
    for kind in FOLDERS:
        suffix = " [%s]" % kind
        if name.endswith(suffix):
            folder, name = kind, name[: -len(suffix)].strip()
            break
    name = name.replace("\\", "/")
    if not name:
        return None
    if ntpath.splitdrive(name)[0] or name.startswith("/") or ".." in name.split("/"):
        raise ValueError("Choose a file inside ComfyUI's %s folder." % folder)
    root = os.path.realpath(FOLDERS[folder]())
    for relative in (name, "whatdreamscost/" + os.path.basename(name), os.path.basename(name)):
        path = os.path.realpath(os.path.join(root, relative))
        if os.path.commonpath((root, path)) != root:
            raise ValueError("Choose a file inside ComfyUI's %s folder." % folder)
        if os.path.isfile(path):
            return path
    return None
