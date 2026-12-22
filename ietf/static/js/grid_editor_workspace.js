(() => {
    "use strict";

    const workspace = document.getElementById("grid-editor-workspace");
    const status = document.getElementById("grid-editor-workspace-status");
    if (!workspace || !status) {
        return;
    }

    const frame = document.getElementById("grid-editor-frame");
    let renewedAt = -Infinity;
    if (frame) {
        const launchURL = frame.getAttribute("src");
        // Intent: Only this workspace's editor frame can ask the host to
        // obtain another authorized handoff. Source: DI-mukuf.
        window.addEventListener("message", (event) => {
            if (
                event.source !== frame.contentWindow
                || event.origin !== workspace.dataset.editorOrigin
                || event.data?.type !== "grid-editor:reauthorize"
                || performance.now() - renewedAt < 2000
            ) {
                return;
            }
            renewedAt = performance.now();
            frame.src = launchURL;
        });
    }

    // Intent: Keep the frame and live edits in place while Datatracker
    // updates the page's own reviewed versions. Source: DI-bonub; DI-mukuf.
    workspace.addEventListener("submit", async (event) => {
        const form = event.target;
        if (!(form instanceof HTMLFormElement) || !form.dataset.gridEditorAction) {
            return;
        }
        event.preventDefault();
        const button = form.querySelector('button[type="submit"]');
        button.disabled = true;
        status.textContent = "";
        let frozen = false;
        try {
            const result = await fetch(form.action, {
                method: "POST",
                body: new FormData(form),
                credentials: "same-origin",
                headers: { Accept: "application/json" },
            });
            if (!result.ok || result.redirected) {
                const data = result.headers.get("Content-Type")?.includes("application/json")
                    ? await result.json()
                    : null;
                status.textContent = data?.detail || "Datatracker could not complete this action.";
                return;
            }
            if (form.dataset.gridEditorAction === "import") {
                window.location.reload();
                return;
            }
            frozen = true;
            const refreshed = await fetch(window.location.href, {
                credentials: "same-origin",
                cache: "no-store",
            });
            if (!refreshed.ok || refreshed.redirected) {
                throw new Error("Could not load reviewed versions.");
            }
            const page = new DOMParser().parseFromString(await refreshed.text(), "text/html");
            const history = page.getElementById("grid-editor-reviewed-versions");
            if (!history) {
                throw new Error("Reviewed versions are unavailable.");
            }
            document.getElementById("grid-editor-reviewed-versions").replaceWith(history);
            status.textContent = "Snapshot frozen.";
        } catch {
            status.textContent = frozen
                ? "Snapshot frozen. Reload the page to see the updated list."
                : "Datatracker could not complete this action.";
        } finally {
            button.disabled = false;
        }
    });
})();
