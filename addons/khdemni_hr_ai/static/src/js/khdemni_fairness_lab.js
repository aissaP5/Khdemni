/** @odoo-module **/

import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { rpc } from "@web/core/network/rpc";
import { useService } from "@web/core/utils/hooks";

export class KhdemniFairnessLab extends Component {
    static template = "khdemni_hr_ai.KhdemniFairnessLab";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");

        this.state = useState({
            loading: true,
            runningAudit: false,
            selectedExperimentType: "all",
            typeFilter: "all",
            statusFilter: "all",
            searchQuery: "",
            data: {
                experiment_id: null,
                name: "",
                experiment_type: "all",
                execution_date: "",
                engine_mode: "",
                algorithm_version: "",
                config_snapshot: "",
                profiles_tested_count: 0,
                pairs_tested_count: 0,
                identity_invariance_rate: 0.0,
                irrelevant_invariance_rate: 0.0,
                wording_resilience_rate: 0.0,
                ranking_stability_rate: 0.0,
                kendall_tau: 0.0,
                max_score_delta: 0.0,
                mean_score_delta: 0.0,
                summary_findings: "",
                recommendations: "",
                test_cases: [],
                is_manager: false
            }
        });

        onWillStart(async () => {
            await this.loadFairnessData();
        });
    }

    async loadFairnessData(experimentType = null) {
        this.state.loading = true;
        try {
            const payload = experimentType ? { experiment_type: experimentType } : {};
            const data = await rpc("/khdemni/fairness/data", payload);
            this.state.data = data;
            if (data.experiment_type) {
                this.state.selectedExperimentType = data.experiment_type;
            }
        } catch (error) {
            console.error("Error loading fairness lab data:", error);
            this.notification.add("Impossible de charger les données du Fairness Lab.", {
                type: "danger",
            });
        } finally {
            this.state.loading = false;
        }
    }

    get availableTypes() {
        const types = new Set((this.state.data.test_cases || []).map((tc) => tc.experiment_type).filter(Boolean));
        return Array.from(types);
    }

    get nonCompliantCount() {
        return (this.state.data.test_cases || []).filter((tc) => !tc.is_compliant).length;
    }

    get filteredTestCases() {
        const query = (this.state.searchQuery || "").trim().toLowerCase();
        return (this.state.data.test_cases || []).filter((tc) => {
            if (this.state.typeFilter !== "all" && tc.experiment_type !== this.state.typeFilter) {
                return false;
            }
            if (this.state.statusFilter === "compliant" && !tc.is_compliant) {
                return false;
            }
            if (this.state.statusFilter === "non_compliant" && tc.is_compliant) {
                return false;
            }
            if (!query) return true;
            return (
                (tc.test_case_name || "").toLowerCase().includes(query) ||
                (tc.observation || "").toLowerCase().includes(query) ||
                (tc.profile_a || "").toLowerCase().includes(query) ||
                (tc.profile_b || "").toLowerCase().includes(query)
            );
        });
    }

    getScoreClass(score) {
        if (score >= 90) return "score-high";
        if (score >= 70) return "score-mid";
        return "score-low";
    }

    onExperimentTypeChange(ev) {
        this.state.selectedExperimentType = ev.target.value;
    }

    setTypeFilter(type) {
        this.state.typeFilter = type;
    }

    setStatusFilter(status) {
        this.state.statusFilter = status;
    }

    onSearchInput(ev) {
        this.state.searchQuery = ev.target.value;
    }

    resetFilters() {
        this.state.typeFilter = "all";
        this.state.statusFilter = "all";
        this.state.searchQuery = "";
    }

    async rerunAudit() {
        if (!this.state.data.is_manager) {
            this.notification.add("Seul le Responsable RH peut exécuter le banc d'essai Fairness Lab.", {
                type: "warning",
            });
            return;
        }
        this.state.runningAudit = true;
        this.state.loading = true;
        try {
            const expType = this.state.selectedExperimentType || "all";
            const newId = await this.orm.create("khdemni.hr.fairness.experiment", [{
                name: `Campagne synthétique (${expType})`,
                experiment_type: expType,
            }]);
            const expId = Array.isArray(newId) ? newId[0] : newId;
            await this.orm.call(
                "khdemni.hr.fairness.experiment",
                "action_run_experiment",
                [[expId]]
            );
            await this.loadFairnessData(expType);
            this.notification.add("Campagne d'audit synthétique exécutée sur le moteur réel.", {
                type: "success",
            });
        } catch (error) {
            console.error("Error re-running fairness audit:", error);
            this.notification.add("Erreur lors de l'exécution de l'audit (droits ou service).", {
                type: "danger",
            });
        } finally {
            this.state.runningAudit = false;
            this.state.loading = false;
        }
    }

    printCertificate() {
        if (!this.state.data.experiment_id) return;
        this.action.doAction({
            type: "ir.actions.report",
            report_name: "khdemni_hr_ai.report_fairness_template",
            report_type: "qweb-pdf",
            context: { active_ids: [this.state.data.experiment_id] }
        });
    }
}

registry.category("actions").add("khdemni.fairness_lab", KhdemniFairnessLab);
