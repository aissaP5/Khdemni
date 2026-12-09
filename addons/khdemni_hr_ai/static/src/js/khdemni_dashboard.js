/** @odoo-module **/

import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { rpc } from "@web/core/network/rpc";
import { useService } from "@web/core/utils/hooks";

export class KhdemniDashboard extends Component {
    static template = "khdemni_hr_ai.KhdemniDashboard";

    setup() {
        this.action = useService("action");
        this.notification = useService("notification");

        this.state = useState({
            loading: true,
            searchQuery: "",
            decisionFilter: "all",
            lastUpdated: "",
            stats: {
                total_candidates: 0,
                active_jobs: 0,
                completed_analyses: 0,
                avg_score: 0.0,
                review_needed_count: 0,
                pipeline_stats: [],
                top_skills: [],
                recent_activities: []
            }
        });

        onWillStart(async () => {
            await this.loadStats();
        });
    }

    async loadStats() {
        this.state.loading = true;
        try {
            const data = await rpc("/khdemni/dashboard/stats", {});
            this.state.stats = data;
            const now = new Date();
            this.state.lastUpdated = now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
        } catch (error) {
            console.error("Error loading KHDEMNI dashboard stats:", error);
            this.notification.add("Impossible de charger les données du tableau de bord.", {
                type: "danger",
            });
        } finally {
            this.state.loading = false;
        }
    }

    get maxPipelineCount() {
        const counts = (this.state.stats.pipeline_stats || []).map((p) => p.count);
        return Math.max(1, ...counts);
    }

    get totalPipelineCount() {
        return (this.state.stats.pipeline_stats || []).reduce((sum, p) => sum + (p.count || 0), 0);
    }

    getPipelineBarWidth(count) {
        if (!count || count <= 0) return 0;
        return Math.max(8, Math.round((count / this.maxPipelineCount) * 100));
    }

    getPipelineShare(count) {
        const total = this.totalPipelineCount;
        if (!total || !count) return 0;
        return Math.round((count / total) * 100);
    }

    get decisionCounts() {
        const activities = this.state.stats.recent_activities || [];
        return {
            all: activities.length,
            pending: activities.filter((a) => ["pending", "review_needed"].includes(a.hr_decision_code)).length,
            shortlisted: activities.filter((a) => a.hr_decision_code === "shortlisted").length,
            hired: activities.filter((a) => a.hr_decision_code === "hired").length,
        };
    }

    get filteredActivities() {
        const query = (this.state.searchQuery || "").trim().toLowerCase();
        const filter = this.state.decisionFilter;
        return (this.state.stats.recent_activities || []).filter((act) => {
            const matchesDecision =
                filter === "all" ||
                (filter === "pending" && ["pending", "review_needed"].includes(act.hr_decision_code)) ||
                act.hr_decision_code === filter;
            if (!matchesDecision) return false;
            if (!query) return true;
            return (
                (act.candidate_name || "").toLowerCase().includes(query) ||
                (act.job_name || "").toLowerCase().includes(query)
            );
        });
    }

    getScoreClass(score) {
        if (score >= 75) return "score-high";
        if (score >= 50) return "score-mid";
        return "score-low";
    }

    getDecisionClass(code) {
        return `decision-${code || "pending"}`;
    }

    onSearchInput(ev) {
        this.state.searchQuery = ev.target.value;
    }

    setDecisionFilter(filter) {
        this.state.decisionFilter = filter;
    }

    resetFilters() {
        this.state.searchQuery = "";
        this.state.decisionFilter = "all";
    }

    openJobs() {
        this.action.doAction("khdemni_hr_ai.action_khdemni_job");
    }

    openNewJob() {
        this.action.doAction({
            name: "Nouveau poste",
            type: "ir.actions.act_window",
            res_model: "khdemni.hr.job",
            views: [[false, "form"]],
            target: "current",
        });
    }

    openCandidates() {
        this.action.doAction("khdemni_hr_ai.action_khdemni_candidate");
    }

    openNewCandidate() {
        this.action.doAction({
            name: "Nouveau candidat",
            type: "ir.actions.act_window",
            res_model: "khdemni.hr.candidate",
            views: [[false, "form"]],
            target: "current",
        });
    }

    openCandidatesByStage(stageCode, stageLabel) {
        this.action.doAction({
            name: `Candidats — ${stageLabel}`,
            type: "ir.actions.act_window",
            res_model: "khdemni.hr.candidate",
            views: [[false, "list"], [false, "form"]],
            domain: [["stage", "=", stageCode]],
            target: "current",
        });
    }

    openCandidatesBySkill(skillName) {
        this.action.doAction({
            name: `Candidats maîtrisant : ${skillName}`,
            type: "ir.actions.act_window",
            res_model: "khdemni.hr.candidate",
            views: [[false, "list"], [false, "form"]],
            domain: [["skill_line_ids.skill_id.name", "ilike", skillName]],
            target: "current",
        });
    }

    openMatches() {
        this.action.doAction("khdemni_hr_ai.action_khdemni_match");
    }

    openPendingMatches() {
        this.action.doAction({
            name: "Analyses à arbitrer",
            type: "ir.actions.act_window",
            res_model: "khdemni.hr.match",
            views: [[false, "list"], [false, "form"]],
            domain: [["hr_decision", "in", ["pending", "review_needed"]]],
            target: "current",
        });
    }

    openMatchWizard() {
        this.action.doAction("khdemni_hr_ai.action_khdemni_match_wizard");
    }

    openFairnessLab() {
        this.action.doAction("khdemni_hr_ai.action_khdemni_fairness_lab");
    }

    openComparison() {
        this.action.doAction("khdemni_hr_ai.action_khdemni_comparison");
    }

    openTrainings() {
        this.action.doAction("khdemni_hr_ai.action_khdemni_training");
    }

    openMatchDetail(matchId) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "khdemni.hr.match",
            res_id: matchId,
            views: [[false, "form"]],
            target: "current"
        });
    }
}

registry.category("actions").add("khdemni.dashboard", KhdemniDashboard);
