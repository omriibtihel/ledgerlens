/**
 * Lecteur de flux Server-Sent Events, indépendant du réseau et de React.
 *
 * EventSource ne sait faire que des GET : pour POST /ask/stream, on lit le corps
 * de la réponse `fetch` avec un lecteur de flux et on découpe les événements ici,
 * selon le format SSE du standard HTML :
 * - lignes terminées par LF, CRLF ou CR ;
 * - `event:` donne le type, `data:` s'accumule (plusieurs lignes jointes par LF) ;
 * - une ligne vide envoie l'événement ; une ligne qui commence par `:` est un commentaire ;
 * - un événement inachevé à la fin du flux est abandonné.
 */

export interface SseMessage {
  event: string;
  data: string;
  id?: string;
}

/** Découpe un texte arrivant par morceaux en messages SSE complets. */
export class SseParser {
  private buffer = "";
  private event = "";
  private data: string[] = [];
  private id: string | undefined;
  private hasData = false;
  /** Le morceau précédent finissait par CR : un LF en tête du suivant appartient au même CRLF. */
  private pendingCr = false;

  push(chunk: string): SseMessage[] {
    if (this.pendingCr && chunk.startsWith("\n")) chunk = chunk.slice(1);
    this.pendingCr = false;
    this.buffer += chunk;

    const messages: SseMessage[] = [];
    let start = 0;
    for (let i = 0; i < this.buffer.length; i++) {
      const ch = this.buffer[i];
      if (ch !== "\n" && ch !== "\r") continue;
      const line = this.buffer.slice(start, i);
      if (ch === "\r") {
        if (i + 1 < this.buffer.length) {
          if (this.buffer[i + 1] === "\n") i++;
        } else {
          this.pendingCr = true;
        }
      }
      start = i + 1;
      const message = this.processLine(line);
      if (message) messages.push(message);
    }
    this.buffer = this.buffer.slice(start);
    return messages;
  }

  private processLine(line: string): SseMessage | null {
    if (line === "") return this.dispatch();
    if (line.startsWith(":")) return null;
    const colon = line.indexOf(":");
    const field = colon === -1 ? line : line.slice(0, colon);
    let value = colon === -1 ? "" : line.slice(colon + 1);
    if (value.startsWith(" ")) value = value.slice(1);
    switch (field) {
      case "event":
        this.event = value;
        break;
      case "data":
        this.data.push(value);
        this.hasData = true;
        break;
      case "id":
        if (!value.includes("\0")) this.id = value;
        break;
      default:
        // `retry` et champs inconnus : sans objet ici
        break;
    }
    return null;
  }

  private dispatch(): SseMessage | null {
    const message: SseMessage | null = this.hasData
      ? { event: this.event || "message", data: this.data.join("\n"), ...(this.id !== undefined && { id: this.id }) }
      : null;
    this.event = "";
    this.data = [];
    this.hasData = false;
    return message;
  }
}

/**
 * Lit un corps de réponse SSE et renvoie les messages au fil de l'eau.
 * Le lecteur est libéré à la fin, sur erreur, ou si l'appelant arrête l'itération.
 */
export async function* readSse(body: ReadableStream<Uint8Array>): AsyncGenerator<SseMessage, void, undefined> {
  const reader = body.getReader();
  const decoder = new TextDecoder("utf-8");
  const parser = new SseParser();
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) {
        yield* parser.push(decoder.decode());
        return;
      }
      yield* parser.push(decoder.decode(value, { stream: true }));
    }
  } finally {
    // annule le flux si l'appelant s'arrête avant la fin (ex. : bouton « Arrêter »)
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
}
