// Anonymous Chromium checks inside the explicitly owned reconstruction runtime.
const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const { createHash } = require("node:crypto");
const { once } = require("node:events");
const fs = require("node:fs/promises");
const net = require("node:net");
const path = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");

const [container, work, manifest, stable, fixture, fictional] = process.argv.slice(2);
assert.match(container, /^jjparallel-dt\.[a-zA-Z0-9]{8}-app$/);
assert.ok(path.isAbsolute(work));
const meeting = "mcp-503-cswg-workshop-status";
const profile = path.join(work, "chrome");
const downloads = path.join(work, "downloads");

async function waitFor(probe) {
    for (let attempt = 0; attempt < 180; attempt++) {
        const result = await probe();
        if (result) return result;
        await delay(100);
    }
    throw new Error("Timed out waiting for the isolated browser or download");
}

async function main() {
    await fs.mkdir(downloads, { mode: 0o700 });
    const expected = (await fs.readFile(manifest, "utf8")).trim().split("\n")
        .map(line => line.split(/\s+/))
        .filter(([, file]) => file.endsWith(".pdf"));
    assert.equal(expected.length, 2);
    const fixtureRows = JSON.parse(await fs.readFile(fixture, "utf8"));
    const abstracts = new Map(fixtureRows.filter(row => row.model === "doc.document")
        .map(row => [row.fields.name, row.fields.abstract]));
    const sockets = new Set();
    const server = net.createServer(socket => {
        sockets.add(socket);
        const relay = spawn("docker", ["exec", "-i", container, "nc", "-w", "8", "127.0.0.1", "18080"],
            { stdio: ["pipe", "pipe", "ignore"] });
        socket.on("error", () => relay.kill());
        socket.on("close", () => { sockets.delete(socket); relay.kill(); });
        relay.stdin.on("error", () => socket.destroy());
        relay.on("error", () => socket.destroy());
        relay.on("exit", () => socket.end());
        socket.pipe(relay.stdin);
        relay.stdout.pipe(socket);
    });
    server.listen(0, "127.0.0.1");
    await once(server, "listening");
    const origin = `http://127.0.0.1:${server.address().port}`;
    const chrome = spawn("google-chrome", [
        "--headless", "--no-first-run", "--disable-background-networking",
        "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
        "--remote-debugging-port=0", `--user-data-dir=${profile}`, "about:blank",
    ], { stdio: "ignore" });
    let socket;
    try {
        const debuggingPort = await waitFor(async () => {
            try {
                return (await fs.readFile(path.join(profile, "DevToolsActivePort"), "utf8")).split("\n")[0];
            } catch (error) {
                if (error.code !== "ENOENT") throw error;
            }
        });
        const targets = await fetch(`http://127.0.0.1:${debuggingPort}/json/list`).then(response => response.json());
        socket = new WebSocket(targets.find(target => target.type === "page").webSocketDebuggerUrl);
        await once(socket, "open");
        const pending = new Map();
        let serial = 0;
        socket.addEventListener("message", event => {
            const message = JSON.parse(event.data);
            pending.get(message.id)?.(message);
        });
        async function command(method, params) {
            const id = ++serial;
            try {
                const result = await new Promise(resolve => {
                    pending.set(id, resolve);
                    socket.send(JSON.stringify({ id, method, params }));
                });
                assert.equal(result.error, undefined);
                return result.result;
            } finally {
                pending.delete(id);
            }
        }
        async function evaluate(expression) {
            const result = await command("Runtime.evaluate", { expression, returnByValue: true });
            return result.result.value;
        }
        await command("Browser.setDownloadBehavior", { behavior: "allow", downloadPath: downloads });
        const hasLink = route => `[...document.links].some(el => el.getAttribute('href') === ${JSON.stringify(route)})`;
        if (fictional) {
            const record = JSON.parse(await fs.readFile(fictional, "utf8"));
            const search = new URL("/doc/search/", origin);
            search.search = new URLSearchParams({ name: "", by: "author", author: record.email, doctypes: "slides" });
            await command("Page.navigate", { url: search.href });
            await waitFor(() => evaluate(hasLink(record.document)));
            await evaluate(`[...document.links].find(el => el.getAttribute("href") === ${JSON.stringify(record.document)}).click()`);
            await waitFor(() => evaluate(`document.querySelector(".slide-attribution")?.innerText.includes(${JSON.stringify(record.presenter)})`));
            const revisionLink = `[...document.querySelectorAll(".revision-list a")].find(el => el.getAttribute("href") === ${JSON.stringify(record.historical)})`;
            await waitFor(() => evaluate(`Boolean(${revisionLink})`));
            await evaluate(`${revisionLink}.click()`);
            await waitFor(() => evaluate(`location.pathname === ${JSON.stringify(record.historical)} && document.body.innerText.includes("old version of the document")`));
            const link = `[...document.querySelectorAll("a[download]")].find(el => el.getAttribute("href") === ${JSON.stringify(record.download)})`;
            await waitFor(() => evaluate(`Boolean(${link})`));
            await evaluate(`${link}.click()`);
            const bytes = await waitFor(async () => {
                try {
                    return await fs.readFile(path.join(downloads, record.filename));
                } catch (error) {
                    if (error.code !== "ENOENT") throw error;
                }
            });
            assert.equal(createHash("sha256").update(bytes).digest("hex"), record.previous_sha256);
            console.log(JSON.stringify({ ...record, bytes: bytes.length, presenter_search: true, historical_download: true }));
            return;
        }
        const hierarchy = "/area/cswg/about/";
        if (stable === "1") {
            await command("Page.navigate", { url: origin + hierarchy });
            await waitFor(() => evaluate(`location.pathname === "${hierarchy}" && document.readyState === "complete"`));
            for (const group of ["Community Systems Working Group", "CSSG", "PromiseGrid"]) {
                assert.ok(await evaluate(`document.body.innerText.toLowerCase().includes(${JSON.stringify(group.toLowerCase())})`),
                    `Expected hierarchy entry is absent: ${group}`);
            }
        }
        const sessionRoute = `/meeting/${meeting}/session/cswg`;
        await command("Page.navigate", { url: origin + sessionRoute });
        const minutes = "/doc/minutes-mcp-503-cswg-workshop-status-202612032300/";
        await waitFor(() => evaluate(hasLink(minutes)));
        const results = [];
        for (const [hash, relative] of expected) {
            const file = path.basename(relative);
            const documentName = file.slice(0, -7);
            const doc = `/doc/${documentName}/`;
            assert.ok(await evaluate(hasLink(doc)), `Session link missing: ${doc}`);
            await evaluate(`[...document.links].find(el => el.getAttribute('href') === ${JSON.stringify(doc)}).click()`);
            await waitFor(() => evaluate(`location.pathname === ${JSON.stringify(doc)} && document.readyState !== 'loading'`));
            const abstract = abstracts.get(documentName)?.trim();
            if (abstract) {
                const cell = `[...document.querySelectorAll("tr")]
                    .find(row => row.querySelector("th")?.textContent.trim() === "Abstract")
                    ?.lastElementChild`;
                const expand = `(${cell})?.querySelector(".show-all")`;
                if (await evaluate(`Boolean(${expand})`)) {
                    await evaluate(`${expand}.click()`);
                    await waitFor(() => evaluate(`Boolean((${cell})?.querySelector(".full:not(.d-none)"))`));
                }
                const rendered = await evaluate(`(${cell})?.innerText`);
                const normalize = value => value.replace(/\s+/g, " ").trim();
                assert.ok(rendered && normalize(rendered) === normalize(abstract), `Reviewed abstract differs: ${doc}`);
            }
            const download = `/meeting/${meeting}/materials/${file}`;
            const anchor = `[...document.querySelectorAll('a[download]')].find(el => el.getAttribute('href') === ${JSON.stringify(download)})`;
            await waitFor(() => evaluate(`Boolean(${anchor})`));
            await evaluate(`${anchor}.click()`);
            const bytes = await waitFor(async () => {
                try {
                    return await fs.readFile(path.join(downloads, file));
                } catch (error) {
                    if (error.code !== "ENOENT") throw error;
                }
            });
            assert.equal(createHash("sha256").update(bytes).digest("hex"), hash, file);
            results.push({ doc, download, bytes: bytes.length, sha256: hash, reviewed_abstract: Boolean(abstract) });
            await command("Page.navigate", { url: origin + sessionRoute });
            await waitFor(() => evaluate(hasLink(minutes)));
        }
        console.log(JSON.stringify({ hierarchy: stable === "1" ? hierarchy : null,
            session: sessionRoute, minutes_link: minutes, files: results }));
    } finally {
        socket?.close();
        if (chrome.exitCode === null && chrome.signalCode === null) {
            const stopped = once(chrome, "exit");
            chrome.kill();
            await stopped;
        }
        for (const active of sockets) active.destroy();
        server.close();
    }
}

const deadline = setTimeout(() => process.kill(process.pid, "SIGTERM"), 90000);
main().catch(error => { console.error(error); process.exitCode = 1; }).finally(() => clearTimeout(deadline));
