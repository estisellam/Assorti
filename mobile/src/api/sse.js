"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.parseSseChunk = parseSseChunk;
function parseSseChunk(buffer) {
    const events = [];
    let working = buffer;
    let splitIndex = working.indexOf("\n\n");
    while (splitIndex >= 0) {
        const frame = working.slice(0, splitIndex);
        working = working.slice(splitIndex + 2);
        const parsed = parseSseFrame(frame);
        if (parsed) {
            events.push(parsed);
        }
        splitIndex = working.indexOf("\n\n");
    }
    return { events, remainder: working };
}
function parseSseFrame(frame) {
    let kind = "message";
    const dataLines = [];
    for (const rawLine of frame.split("\n")) {
        const line = rawLine.replace(/\r$/, "");
        if (!line || line.startsWith(":")) {
            continue;
        }
        if (line.startsWith("event:")) {
            kind = line.slice(6).trim() || "message";
            continue;
        }
        if (line.startsWith("data:")) {
            dataLines.push(line.slice(5).trimStart());
        }
    }
    if (!dataLines.length) {
        return null;
    }
    const payloadText = dataLines.join("\n");
    try {
        return { kind, data: JSON.parse(payloadText) };
    }
    catch {
        return { kind, data: { text: payloadText } };
    }
}
