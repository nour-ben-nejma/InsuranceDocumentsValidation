import { createFileRoute, useNavigate, Link } from "@tanstack/react-router";
import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card } from "@/components/ui/card";
import { Loader2, ArrowLeft } from "lucide-react";
import { useCreateDossier, useDossiers } from "@/hooks/use-dossiers";

export const Route = createFileRoute("/nouveau")({
  component: NouveauDossier,
});

function formatTodayPrefix() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `DOS-${y}${m}${d}-`;
}

function NouveauDossier() {
  const navigate = useNavigate();
  const { data: dossiers } = useDossiers();
  const createMutation = useCreateDossier();
  const [numero, setNumero] = useState("");
  const [numeroEdited, setNumeroEdited] = useState(false);
  const [client, setClient] = useState("");

  const suggestedNumero = useMemo(() => {
    const prefix = formatTodayPrefix();
    let maxSeq = 0;
    for (const d of dossiers ?? []) {
      if (d.numero?.startsWith(prefix)) {
        const suffix = d.numero.slice(prefix.length);
        if (/^\d+$/.test(suffix)) {
          maxSeq = Math.max(maxSeq, Number(suffix));
        }
      }
    }
    return `${prefix}${String(maxSeq + 1).padStart(3, "0")}`;
  }, [dossiers]);

  useEffect(() => {
    if (!numeroEdited) {
      setNumero(suggestedNumero);
    }
  }, [suggestedNumero, numeroEdited]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!client.trim()) {
      toast.error("Veuillez renseigner le nom du client.");
      return;
    }
    try {
      const dossier = await createMutation.mutateAsync({
        client: client.trim(),
        numero: numero.trim() || undefined,
      });
      toast.success(`Dossier ${dossier.numero} créé`);
      navigate({ to: "/dossier/$id", params: { id: dossier.id } });
    } catch {
      toast.error("Erreur lors de la création du dossier. Le serveur est-il démarré ?");
    }
  };

  return (
    <AppShell>
      <div className="p-8 max-w-3xl mx-auto">
        <Link
          to="/"
          className="inline-flex items-center text-sm text-muted-foreground hover:text-foreground mb-4"
        >
          <ArrowLeft className="h-4 w-4 mr-1" />
          Retour aux dossiers
        </Link>
        <h1 className="text-2xl font-semibold tracking-tight">Nouveau dossier</h1>
        <p className="text-sm text-muted-foreground mt-1 mb-8">
          Le numéro de dossier est pré-rempli automatiquement (modifiable). Renseignez le nom du client.
        </p>

        <Card className="p-6">
          <form onSubmit={submit} className="space-y-5">
            <div className="space-y-2">
              <Label htmlFor="numero">Numéro de dossier</Label>
              <Input
                id="numero"
                placeholder={suggestedNumero}
                value={numero}
                onChange={(e) => {
                  setNumeroEdited(true);
                  setNumero(e.target.value);
                }}
                maxLength={40}
              />
              <p className="text-xs text-muted-foreground">
                Généré automatiquement, vous pouvez le modifier si besoin.
              </p>
            </div>
            <div className="space-y-2">
              <Label htmlFor="client">Nom du client</Label>
              <Input
                id="client"
                placeholder="Ex: Mohamed Ben Ali"
                value={client}
                onChange={(e) => setClient(e.target.value)}
                maxLength={80}
                autoFocus
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="ghost" asChild type="button">
                <Link to="/">Annuler</Link>
              </Button>
              <Button type="submit" disabled={createMutation.isPending}>
                {createMutation.isPending && <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />}
                Créer le dossier
              </Button>
            </div>
          </form>
        </Card>
      </div>
    </AppShell>
  );
}