/** @odoo-module **/

import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { rpc } from "@web/core/network/rpc";
import { useService } from "@web/core/utils/hooks";

export class KhdemniComparison extends Component {
    static template = "khdemni_hr_ai.KhdemniComparison";

    setup() {
        this.action = useService("action");
        this.orm = useService("orm");
        this.notification = useService("notification");

        this.state = useState({
            loading: true,
            updatingMatchId: null,
            selectedJobId: null,
            isManager: false,
            sortBy: "overall_score",
            filterMode: "all",
            searchQuery: "",
            availableJobs: [],
            selectedJob: null,
            candidates: []
        });

        onWillStart(async () => {
            await this.loadData();
        });
    }

    async loadData(jobId = null) {
        this.state.loading = true;
        try {
            const data = await rpc("/khdemni/candidates/compare", { job_id: jobId });
            this.state.availableJobs = data.available_jobs || [];
            this.state.selectedJob = data.selected_job;
            this.state.candidates = data.candidates || [];
            this.state.isManager = Boolean(data.is_manager);
            if (data.selected_job) {
                this.state.selectedJobId = data.selected_job.id;
            }
        } catch (error) {
            console.error("Error loading comparison data:", error);
            this.notification.add("Impossible de charger les données du comparateur.", {
                type: "danger",
            });
        } finally {
            this.state.loading = false;
        }
    }

    get filterCounts() {
        const list = this.state.candidates || [];
        return {
            all: list.length,
            high: list.filter((c) => (c.overall_score || 0) >= 75).length,
            pending: list.filter((c) => ["pending", "review_needed"].includes(c.hr_decision_code)).length,
            shortlisted: list.filter((c) => c.hr_decision_code === "shortlisted").length,
        };
    }

    get sortedCandidates() {
        const key = this.state.sortBy;
        const query = (this.state.searchQuery || "").trim().toLowerCase();
        const mode = this.state.filterMode;

        return [...(this.state.candidates || [])]
            .filter((c) => {
                if (mode === "high" && (c.overall_score || 0) < 75) return false;
                if (mode === "pending" && !["pending", "review_needed"].includes(c.hr_decision_code)) return false;
                if (mode === "shortlisted" && c.hr_decision_code !== "shortlisted") return false;
                if (!query) return true;
                return (
                    (c.name || "").toLowerCase().includes(query) ||
                    (c.reference || "").toLowerCase().includes(query) ||
                    (c.current_role || "").toLowerCase().includes(query)
                );
            })
            .sort((a, b) => (b[key] || 0) - (a[key] || 0));
    }

    get topScore() {
        if (!this.state.candidates || this.state.candidates.length === 0) return 0;
        return Math.max(...this.state.candidates.map((c) => c.overall_score || 0));
    }

    getScoreClass(score) {
        if (score >= 75) return "score-high";
        if (score >= 50) return "score-mid";
        return "score-low";
    }

    getDecisionClass(code) {
        return `decision-${code || "pending"}`;
    }

    setFilterMode(mode) {
        this.state.filterMode = mode;
    }

    onSearchInput(ev) {
        this.state.searchQuery = ev.target.value;
    }

    resetFilters() {
        this.state.filterMode = "all";
        this.state.searchQuery = "";
    }

    onJobChange(ev) {
        const jobId = parseInt(ev.target.value);
        if (jobId) {
            this.resetFilters();
            this.loadData(jobId);
        }
    }

    onSortChange(ev) {
        this.state.sortBy = ev.target.value;
    }

    async takeDecision(candidate, method, successMessage) {
        if (!candidate.match_id) return;
        this.state.updatingMatchId = candidate.match_id;
        try {
            await this.orm.call("khdemni.hr.match", method, [[candidate.match_id]]);
            this.notification.add(successMessage, { type: "success" });
            await this.loadData(this.state.selectedJobId);
        } catch (error) {
            console.error("Error updating HR decision:", error);
            this.notification.add("Erreur lors de la mise à jour de la décision RH.", {
                type: "danger",
            });
        } finally {
            this.state.updatingMatchId = null;
        }
    }

    async openTrainingRecommendations(matchId) {
        if (!matchId) return;
        try {
            const action = await this.orm.call("khdemni.hr.match", "action_recommend_training", [[matchId]]);
            if (action) {
                this.action.doAction(action);
            }
        } catch (error) {
            console.error("Error opening training recommendations:", error);
        }
    }

    openMatchForm(matchId) {
        if (!matchId) return;
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "khdemni.hr.match",
            res_id: matchId,
            views: [[false, "form"]],
            target: "current"
        });
    }

    openCandidateForm(candidateId) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "khdemni.hr.candidate",
            res_id: candidateId,
            views: [[false, "form"]],
            target: "current"
        });
    }

    openMatchWizard() {
        this.action.doAction({
            name: "Lancer le matching IA",
            type: "ir.actions.act_window",
            res_model: "khdemni.hr.match.wizard",
            views: [[false, "form"]],
            view_mode: "form",
            target: "new",
            context: {
                default_job_id: this.state.selectedJobId
            }
        });
    }
}

registry.category("actions").add("khdemni.comparison", KhdemniComparison);
