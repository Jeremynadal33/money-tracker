import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { pasteSource, refreshSource, uploadSource } from "@/api/endpoints";
import type { Source } from "@/api/types";
import { Button } from "@/components/Button";
import { TextAreaField } from "@/components/Field";
import { Modal } from "@/components/Modal";

const URL_PATTERN = /(https?:\/\/\S+)/;

function Step({ text }: { text: string }) {
    const [before, url, after] = text.split(URL_PATTERN);
    return (
        <li>
            {before}
            {url && (
                <a href={url} target="_blank" rel="noreferrer" style={{ wordBreak: "break-all" }}>
                    {url}
                </a>
            )}
            {after}
        </li>
    );
}

export function UpdateModal({ source, onClose }: { source: Source; onClose: () => void }) {
    const queryClient = useQueryClient();
    const [file, setFile] = useState<File | null>(null);
    const [text, setText] = useState("");
    const mutation = useMutation({
        mutationFn: () => {
            if (source.mode === "upload" && file) return uploadSource(source.name, file);
            if (source.mode === "paste") return pasteSource(source.name, text);
            return refreshSource(source.name);
        },
        onSuccess: () => {
            void queryClient.invalidateQueries({ queryKey: ["runs"] });
            void queryClient.invalidateQueries({ queryKey: ["sources"] });
            onClose();
        },
    });

    const canReadClipboard = typeof navigator !== "undefined" && typeof navigator.clipboard?.readText === "function";

    async function pasteFromClipboard() {
        try {
            setText(await navigator.clipboard.readText());
        } catch {
            // permission refused: the user can still paste manually in the field
        }
    }

    function submit(event: FormEvent) {
        event.preventDefault();
        mutation.mutate();
    }

    const ready = source.mode === "fetch" || (source.mode === "upload" ? file !== null : text.trim() !== "");
    return (
        <Modal title={`Mettre à jour ${source.label}`} onClose={onClose}>
            <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 16 }}>
                <ol style={{ margin: 0, paddingLeft: 20, display: "flex", flexDirection: "column", gap: 6 }}>
                    {source.procedure.map((step) => (
                        <Step key={step} text={step} />
                    ))}
                </ol>
                {source.mode === "upload" && (
                    <label>
                        <span className="eyebrow">Document (PDF)</span>
                        <br />
                        <input
                            type="file"
                            accept="application/pdf"
                            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
                        />
                    </label>
                )}
                {source.mode === "paste" && (
                    <TextAreaField
                        label="JSON de la synthèse"
                        rows={8}
                        value={text}
                        onChange={(event) => setText(event.target.value)}
                        placeholder='{"grandesFamilles": …}'
                        autoCapitalize="off"
                        autoCorrect="off"
                        spellCheck={false}
                    />
                )}
                {source.mode === "paste" && canReadClipboard && (
                    <Button type="button" variant="secondary" onClick={() => void pasteFromClipboard()}>
                        Coller depuis le presse-papiers
                    </Button>
                )}
                {mutation.isError && (
                    <p role="alert" className="negative" style={{ margin: 0 }}>
                        {mutation.error.message}
                    </p>
                )}
                <div className="toolbar" style={{ justifyContent: "flex-end" }}>
                    <Button type="button" variant="secondary" onClick={onClose}>
                        Annuler
                    </Button>
                    <Button type="submit" disabled={!ready || mutation.isPending}>
                        {source.mode === "fetch" ? "Lancer la mise à jour" : "Importer"}
                    </Button>
                </div>
            </form>
        </Modal>
    );
}
