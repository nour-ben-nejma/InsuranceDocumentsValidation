import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, AlertTriangle, Loader2, RotateCcw } from "lucide-react";
import { toast } from "sonner";
import { AppShell } from "@/components/app-shell";
import { Card } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { DEFAULT_SETTINGS, normalizeApiUrl, useSettingsStore } from "@/lib/settings";

export const Route = createFileRoute("/parametres")({
  component: Parametres,
});

type HealthStatus =
  | { state: "idle" }
  | { state: "checking" }
  | { state: "ok"; modelLoaded: boolean; device?: string }
  | { state: "error"; message: string };

function Parametres() {
  const queryClient = useQueryClient();
  const storedAgentName = useSettingsStore((s) => s.agentName);
  const storedAgency = useSettingsStore((s) => s.agency);
  const storedApiUrl = useSettingsStore((s) => s.apiUrl);
  const saveSettings = useSettingsStore((s) => s.saveSettings);
  const resetSettings = useSettingsStore((s) => s.resetSettings);

  const [agentName, setAgentName] = useState(DEFAULT_SETTINGS.agentName);
  const [agency, setAgency] = useState(DEFAULT_SETTINGS.agency);
  const [apiUrl, setApiUrl] = useState(DEFAULT_SETTINGS.apiUrl);
  const [health, setHealth] = useState<HealthStatus>({ state: "idle" });

  useEffect(() => {
    setAgentName(storedAgentName);
    setAgency(storedAgency);
    setApiUrl(storedApiUrl);
  }, [storedAgentName, storedAgency, storedApiUrl]);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmedName = agentName.trim();
    const trimmedAgency = agency.trim();
    const normalizedUrl = normalizeApiUrl(apiUrl);

    if (!trimmedName) {
      toast.error("Le nom de l'agent ne peut pas être vide.");
      return;
    }

    if (normalizedUrl && !/^https?:\/\/.+/i.test(normalizedUrl)) {
      toast.error("L'URL de l'API doit commencer par http:// ou https://");
      return;
    }

    const nextApiUrl = normalizedUrl || DEFAULT_SETTINGS.apiUrl;
    const apiChanged = nextApiUrl !== storedApiUrl;

    saveSettings({
      agentName: trimmedName,
      agency: trimmedAgency,
      apiUrl: nextApiUrl,
    });
    setAgentName(trimmedName);
    setAgency(trimmedAgency);
    setApiUrl(nextApiUrl);

    if (apiChanged) {
      setHealth({ state: "idle" });
      queryClient.invalidateQueries({ queryKey: ["dossiers"] });
      queryClient.invalidateQueries({ queryKey: ["dossier"] });
    }

    toast.success("Paramètres enregistrés");
  };

  const handleTestConnection = async () => {
    const base = normalizeApiUrl(apiUrl);
    if (!/^https?:\/\/.+/i.test(base)) {
      setHealth({
        state: "error",
        message: "L'URL de l'API doit commencer par http:// ou https://",
      });
      return;
    }

    setHealth({ state: "checking" });
    try {
      const res = await fetch(`${base}/health`);
      if (!res.ok) {
        setHealth({
          state: "error",
          message: `Le serveur a répondu avec le statut HTTP ${res.status}.`,
        });
        return;
      }
      const data = await res.json();
      setHealth({
        state: "ok",
        modelLoaded: Boolean(data.model_loaded),
        device: data.device,
      });
    } catch {
      setHealth({
        state: "error",
        message: "Impossible de joindre le serveur API. Vérifiez qu'il est démarré.",
      });
    }
  };

  const handleReset = () => {
    resetSettings();
    setAgentName(DEFAULT_SETTINGS.agentName);
    setAgency(DEFAULT_SETTINGS.agency);
    setApiUrl(DEFAULT_SETTINGS.apiUrl);
    setHealth({ state: "idle" });
    queryClient.invalidateQueries({ queryKey: ["dossiers"] });
    queryClient.invalidateQueries({ queryKey: ["dossier"] });
    toast.success("Paramètres réinitialisés");
  };

  return (
    <AppShell>
      <div className="p-8 max-w-3xl mx-auto">
        <h1 className="text-2xl font-semibold tracking-tight">Paramètres</h1>
        <p className="text-sm text-muted-foreground mt-1 mb-6">
          Configuration de l'agent et de la connexion à l'API de vérification.
        </p>
        <Card className="p-6">
          <form onSubmit={handleSave} className="space-y-5">
            <div className="space-y-2">
              <Label htmlFor="agent-name">Nom de l'agent</Label>
              <Input
                id="agent-name"
                value={agentName}
                onChange={(e) => setAgentName(e.target.value)}
                placeholder="Ex: Ben Nejma Nour"
                maxLength={80}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="agency">Agence</Label>
              <Input
                id="agency"
                value={agency}
                onChange={(e) => setAgency(e.target.value)}
                placeholder="Ex: Tunis Centre"
                maxLength={80}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="api-url">Endpoint API</Label>
              <div className="flex gap-2">
                <Input
                  id="api-url"
                  value={apiUrl}
                  onChange={(e) => {
                    setApiUrl(e.target.value);
                    if (health.state !== "idle") setHealth({ state: "idle" });
                  }}
                  placeholder={DEFAULT_SETTINGS.apiUrl}
                  className="font-mono text-sm"
                />
                <Button
                  type="button"
                  variant="outline"
                  onClick={handleTestConnection}
                  disabled={health.state === "checking"}
                  className="shrink-0"
                >
                  {health.state === "checking" && (
                    <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
                  )}
                  Tester
                </Button>
              </div>
              <p className="text-xs text-muted-foreground">
                URL de base du backend FastAPI (par défaut :{" "}
                <code className="bg-muted px-1 rounded">{DEFAULT_SETTINGS.apiUrl}</code>).
              </p>

              {health.state === "ok" && (
                <div className="flex items-center gap-2 text-xs text-success bg-success/10 border border-success/30 rounded-md px-3 py-2">
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  <span>
                    Connexion réussie · Modèle{" "}
                    {health.modelLoaded ? "chargé" : "non chargé"}
                    {health.device ? ` (${health.device})` : ""}
                  </span>
                </div>
              )}

              {health.state === "error" && (
                <div className="flex items-center gap-2 text-xs text-destructive bg-destructive/10 border border-destructive/30 rounded-md px-3 py-2">
                  <AlertTriangle className="h-4 w-4 shrink-0" />
                  <span>{health.message}</span>
                </div>
              )}
            </div>

            <div className="flex items-center justify-between gap-2 pt-2">
              <Button type="button" variant="ghost" onClick={handleReset}>
                <RotateCcw className="h-4 w-4 mr-1.5" />
                Réinitialiser
              </Button>
              <Button type="submit">Enregistrer</Button>
            </div>
          </form>
        </Card>
      </div>
    </AppShell>
  );
}