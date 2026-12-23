# How Fly Notes works

## Architecture

The package has three layers. `ui/` builds the window, `model/` holds the tasks, and
`platform/` handles the Windows-specific parts.

```mermaid
flowchart TD
    main["__main__.py<br/>startup: DPI, logging, single-instance check"]

    subgraph ui["ui/"]
        app["app.py<br/>FlyNotesApp"]
        widgets["header · entry · task_list · footer · link"]
        item["task_item.py · checkbox.py · inline_editor.py<br/>one task row"]
    end

    subgraph model["model/"]
        store["store.py<br/>TaskManager: tasks, undo, saving"]
        task["task.py<br/>Task record"]
        reorder["reorder.py<br/>drag-and-drop decisions"]
    end

    subgraph platform["platform/"]
        win["window_controller.py · window_frame.py<br/>drag, resize, taskbar proxy, rounded corners"]
        state["window_state.py<br/>state.json, monitor checks"]
        single["single_instance.py<br/>one copy per tasks file"]
    end

    config["config/<br/>defaults + config.json"]
    paths["paths.py<br/>data folder"]

    main --> single
    main --> app
    app --> widgets
    widgets --> item
    app --> store
    store --> task
    app --> reorder
    app --> win
    app --> state
    ui --> config
    win --> config
    config --> paths
```

- `FlyNotesApp` owns the UI and connects it to `TaskManager`, which holds the task list.
- `model/`, `window_state.py`, `single_instance.py` and `paths.py` don't use Tkinter, so
  they can be tested without a window.

## Saving and recovery

Every change schedules a save half a second later, so a burst of edits becomes one write.
Closing the app saves immediately. The save is scheduled with Tk's `after()`, so it runs on
the UI thread: there are no background threads or locks.

```mermaid
flowchart LR
    change([Any change]) --> wait["Wait 0.5 s<br/>(later changes restart the wait)"]
    wait --> tmp["Write to a temp file<br/>and flush it to disk"]
    tmp --> bak["Copy the current tasks.json<br/>to tasks.json.bak"]
    bak --> swap["Atomically replace tasks.json<br/>with the temp file"]
```

On startup, a `tasks.json` that can't be read is never overwritten:

```mermaid
flowchart TD
    load([Load tasks.json]) --> ok{Readable?}
    ok -- Yes --> run([Start])
    ok -- No --> aside["Move it aside as<br/>tasks.corrupt-(timestamp).json"]
    aside --> backup{Readable tasks.json.bak?}
    backup -- Yes --> restore["Restore the backup<br/>and say so"] --> run
    backup -- No --> empty["Start with an empty list<br/>and say so"] --> run
```

Individual malformed tasks are skipped, and a copy of the original file is kept. If the
unreadable file can't even be moved aside, saving is turned off for that session, so nothing
can overwrite it.

## Borderless window on Windows

The window is drawn without the native frame (Tk's `overrideredirect`). On Windows, that also
removes it from the taskbar. Fly Notes therefore keeps a hidden, normal "proxy" window that
holds the taskbar button:

- **Minimize** hides the main window and minimizes the proxy.
- **Clicking the taskbar button** restores the proxy, which brings the main window back.
