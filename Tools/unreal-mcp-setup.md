# First-Time MCP Server Setup

Read this when the `unreal-mcp` connection is not yet working for a project. This plugin connects directly over HTTP to the editor's built-in MCP server; no client configuration file is needed — the plugin manifest already pins the endpoint (`http://127.0.0.1:8000/mcp`).

The goal is two things:
1. Enable the `ModelContextProtocol` and `AllToolsets` plugins in the project.
2. Make the editor auto-start the MCP server on launch.

For a project you created, make these changes yourself. For the user's existing project, tell them you are adding the two plugins (it is a project change) and confirm the file path first.

## 1. Enable the plugins in the `.uproject`

Two plugins are required. `ModelContextProtocol` is the server and transport; `AllToolsets` provides the tools. With only `ModelContextProtocol` enabled the server starts but exposes no tools.

Open the project's `.uproject` file. In the `Plugins` array, ensure both entries:

```json
{
  "Name": "ModelContextProtocol",
  "Enabled": true
},
{
  "Name": "AllToolsets",
  "Enabled": true
}
```

If the array doesn't exist, create it. If either entry exists with `"Enabled": false`, flip it to `true`.

`AllToolsets` is an editor-only aggregator with `EnabledByDefault` off, so it must be enabled explicitly. To expose only a subset of tools, enable the specific toolset plugins you want instead of `AllToolsets`. `AllToolsets` can also enable toolsets that pull in other plugins (GameFeatures, for example, which logs an error at every start in a project without a `GameFeatureData` asset-manager rule); listing only the toolsets the work needs avoids that. Mark them all `"TargetAllowList": ["Editor"]` so nothing of MCP is packaged.

## 2. Enable auto-start

The default is for the MCP server to stay stopped. To start it manually in a session, run `ModelContextProtocol.StartServer` from the editor console.

To start it automatically on every editor launch, add the snippet below to the per-user editor config file:

`<Project>/Saved/Config/<Platform>Editor/EditorPerProjectUserSettings.ini`

This is the file the editor writes when you toggle the setting in Editor Preferences. It is per-user and not source-controlled.

```ini
[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]
bAutoStartServer=True
```

A command-line alternative also works: pass `-ModelContextProtocolStartServer` to the editor. Prefer the `.ini` because it's persistent.

**Port changes and this plugin.** The manifest pins the default endpoint. Keep `ServerPortNumber=8000` and `ServerUrlPath=/mcp`; a custom port breaks the connection, and any edit to the installed plugin manifest is overwritten on every plugin update.

## Verifying

After the editor is running with the plugins enabled and auto-start on:

- The Output Log shows MCP server startup messages.
- `list_toolsets` (one of the three tool-search meta-tools) returns successfully.
- The `unreal-mcp` connection shows as connected under `/plugins`.

If any of these fail, see `operations.md` for recovery. You can start an editor yourself with `-ModelContextProtocolStartServer` on its command line (`scripts/ue-editor.ps1` on Windows); an editor the user started is theirs - ask before restarting it.
