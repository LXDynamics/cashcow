"""
CashCow Web API - Report generation utilities.

This module provides WebReportGenerator and ReportTemplateManager classes
for generating and managing reports through the API.
"""

import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from cashcow.engine.cashflow import CashFlowEngine
from cashcow.engine.kpis import KPICalculator
from cashcow.storage.database import EntityStore

from .models.reports import (
    ReportFormat,
    ReportGenerationStatus,
    ReportProgress,
    ReportRequest,
    ReportResponse,
    ReportTemplate,
    ReportType,
)


class ReportTemplateManager:
    """Manages report templates for the API."""

    def __init__(self) -> None:
        """Initialize the template manager with default templates."""
        self._templates: Dict[str, Dict[str, Any]] = {}
        self._custom_templates: Dict[str, Dict[str, Any]] = {}
        self._initialize_default_templates()

    def _initialize_default_templates(self) -> None:
        """Initialize built-in report templates."""
        self._templates = {
            "cash_flow": {
                "id": "cash_flow",
                "name": "Cash Flow Report",
                "description": "Detailed cash flow analysis with projections",
                "type": ReportType.CASH_FLOW,
                "supported_formats": [
                    ReportFormat.HTML,
                    ReportFormat.PDF,
                    ReportFormat.EXCEL,
                    ReportFormat.CSV,
                ],
                "parameters": {
                    "forecast_months": {
                        "name": "forecast_months",
                        "type": "number",
                        "required": False,
                        "default_value": 12,
                        "description": "Number of months to forecast",
                    },
                    "scenario": {
                        "name": "scenario",
                        "type": "string",
                        "required": False,
                        "default_value": "baseline",
                        "description": "Scenario to use for calculations",
                    },
                },
                "is_custom": False,
            },
            "kpi_dashboard": {
                "id": "kpi_dashboard",
                "name": "KPI Dashboard",
                "description": "Key performance indicators dashboard",
                "type": ReportType.KPI_DASHBOARD,
                "supported_formats": [ReportFormat.HTML, ReportFormat.PDF],
                "parameters": {
                    "kpi_categories": {
                        "name": "kpi_categories",
                        "type": "array",
                        "required": False,
                        "description": "KPI categories to include",
                    },
                },
                "is_custom": False,
            },
            "entity_summary": {
                "id": "entity_summary",
                "name": "Entity Summary",
                "description": "Summary of all entities by type",
                "type": ReportType.ENTITY_SUMMARY,
                "supported_formats": [
                    ReportFormat.HTML,
                    ReportFormat.PDF,
                    ReportFormat.EXCEL,
                    ReportFormat.CSV,
                ],
                "parameters": {
                    "group_by": {
                        "name": "group_by",
                        "type": "string",
                        "required": False,
                        "default_value": "type",
                        "description": "How to group entities",
                    },
                },
                "is_custom": False,
            },
            "scenario_comparison": {
                "id": "scenario_comparison",
                "name": "Scenario Comparison",
                "description": "Compare multiple scenarios side by side",
                "type": ReportType.SCENARIO_COMPARISON,
                "supported_formats": [ReportFormat.HTML, ReportFormat.PDF, ReportFormat.EXCEL],
                "parameters": {
                    "scenarios": {
                        "name": "scenarios",
                        "type": "array",
                        "required": True,
                        "description": "Scenarios to compare",
                    },
                },
                "is_custom": False,
            },
            "executive_summary": {
                "id": "executive_summary",
                "name": "Executive Summary",
                "description": "High-level executive summary report",
                "type": ReportType.EXECUTIVE_SUMMARY,
                "supported_formats": [ReportFormat.HTML, ReportFormat.PDF],
                "parameters": {},
                "is_custom": False,
            },
        }

    def list_templates(self) -> List[ReportTemplate]:
        """List all available templates."""
        templates = []
        for template_data in self._templates.values():
            templates.append(ReportTemplate(**template_data))
        for template_data in self._custom_templates.values():
            templates.append(ReportTemplate(**template_data))
        return templates

    def get_template(self, template_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific template by ID."""
        if template_id in self._templates:
            return self._templates[template_id]
        if template_id in self._custom_templates:
            return self._custom_templates[template_id]
        return None

    def get_template_preview(self, template_id: str) -> Optional[Dict[str, Any]]:
        """Get template preview information."""
        template = self.get_template(template_id)
        if not template:
            return None
        return {
            "id": template["id"],
            "name": template["name"],
            "description": template["description"],
            "preview_sections": ["summary", "charts", "data_tables"],
            "estimated_generation_time": 30,
        }

    def validate_template_parameters(
        self, template_id: str, parameters: Dict[str, Any]
    ) -> List[str]:
        """Validate parameters against template requirements."""
        errors = []
        template = self.get_template(template_id)
        if not template:
            errors.append(f"Template not found: {template_id}")
            return errors

        template_params = template.get("parameters", {})
        for param_name, param_config in template_params.items():
            if param_config.get("required", False) and param_name not in parameters:
                errors.append(f"Required parameter missing: {param_name}")

        return errors

    def create_custom_template(self, template_config: Dict[str, Any]) -> str:
        """Create a new custom template."""
        template_id = f"custom_{uuid.uuid4().hex[:8]}"
        template_config["id"] = template_id
        template_config["is_custom"] = True
        self._custom_templates[template_id] = template_config
        return template_id

    def update_custom_template(
        self, template_id: str, template_config: Dict[str, Any]
    ) -> bool:
        """Update an existing custom template."""
        if template_id not in self._custom_templates:
            return False
        self._custom_templates[template_id].update(template_config)
        return True

    def delete_custom_template(self, template_id: str) -> bool:
        """Delete a custom template."""
        if template_id not in self._custom_templates:
            return False
        del self._custom_templates[template_id]
        return True


class WebReportGenerator:
    """Generates reports for the web API."""

    def __init__(
        self,
        store: EntityStore,
        engine: CashFlowEngine,
        kpi_calculator: KPICalculator,
    ) -> None:
        """Initialize the report generator."""
        self.store = store
        self.engine = engine
        self.kpi_calculator = kpi_calculator
        self._reports: Dict[str, ReportResponse] = {}
        self._progress: Dict[str, ReportProgress] = {}
        self._output_dir = Path("reports/output")
        self._output_dir.mkdir(parents=True, exist_ok=True)

    async def generate_report(self, request: ReportRequest) -> ReportResponse:
        """Generate a report based on the request."""
        report_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        # Initialize progress tracking
        self._progress[report_id] = ReportProgress(
            report_id=report_id,
            status=ReportGenerationStatus.IN_PROGRESS,
            progress_percentage=0,
            current_step="Initializing report generation",
        )

        try:
            # Update progress
            self._progress[report_id].progress_percentage = 25
            self._progress[report_id].current_step = "Loading data"

            # Generate report content based on template
            file_path = await self._generate_report_content(report_id, request)

            # Update progress
            self._progress[report_id].progress_percentage = 100
            self._progress[report_id].current_step = "Complete"
            self._progress[report_id].status = ReportGenerationStatus.COMPLETED

            # Create response
            report = ReportResponse(
                report_id=report_id,
                title=request.title or f"Report {report_id[:8]}",
                template_id=request.template_id,
                format=request.format,
                status=ReportGenerationStatus.COMPLETED,
                created_at=now,
                completed_at=datetime.now(timezone.utc),
                file_path=str(file_path) if file_path else None,
                file_size=file_path.stat().st_size if file_path and file_path.exists() else None,
                download_url=f"/api/reports/{report_id}/download",
                metadata={
                    "parameters": request.parameters,
                    "filters": request.filters.model_dump() if request.filters else None,
                },
            )

            self._reports[report_id] = report
            return report

        except Exception as e:
            self._progress[report_id].status = ReportGenerationStatus.FAILED
            self._progress[report_id].error_details = str(e)

            report = ReportResponse(
                report_id=report_id,
                title=request.title or f"Report {report_id[:8]}",
                template_id=request.template_id,
                format=request.format,
                status=ReportGenerationStatus.FAILED,
                created_at=now,
                error_message=str(e),
            )
            self._reports[report_id] = report
            raise

    async def _generate_report_content(
        self, report_id: str, request: ReportRequest
    ) -> Optional[Path]:
        """Generate the actual report content."""
        # Determine file extension
        format_extensions = {
            ReportFormat.HTML: ".html",
            ReportFormat.PDF: ".pdf",
            ReportFormat.EXCEL: ".xlsx",
            ReportFormat.CSV: ".csv",
            ReportFormat.JSON: ".json",
        }
        ext = format_extensions.get(request.format, ".html")
        file_path = self._output_dir / f"report_{report_id}{ext}"

        # Generate content based on format
        if request.format == ReportFormat.HTML:
            content = self._generate_html_report(request)
            file_path.write_text(content)
        elif request.format == ReportFormat.JSON:
            import json

            content = self._generate_json_report(request)
            file_path.write_text(json.dumps(content, indent=2, default=str))
        elif request.format == ReportFormat.CSV:
            content = self._generate_csv_report(request)
            file_path.write_text(content)
        else:
            # For PDF and Excel, create a placeholder
            content = self._generate_html_report(request)
            file_path.write_text(content)

        return file_path

    def _generate_html_report(self, request: ReportRequest) -> str:
        """Generate HTML report content."""
        title = request.title or "CashCow Report"
        return f"""<!DOCTYPE html>
<html>
<head>
    <title>{title}</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        h1 {{ color: #333; }}
        .section {{ margin: 20px 0; padding: 15px; border: 1px solid #ddd; }}
        .metric {{ display: inline-block; margin: 10px; padding: 10px; background: #f5f5f5; }}
    </style>
</head>
<body>
    <h1>{title}</h1>
    <div class="section">
        <h2>Report Summary</h2>
        <p>Template: {request.template_id}</p>
        <p>Generated: {datetime.now(timezone.utc).isoformat()}</p>
    </div>
    <div class="section">
        <h2>Parameters</h2>
        <pre>{request.parameters}</pre>
    </div>
</body>
</html>"""

    def _generate_json_report(self, request: ReportRequest) -> Dict[str, Any]:
        """Generate JSON report content."""
        return {
            "title": request.title or "CashCow Report",
            "template_id": request.template_id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "parameters": request.parameters,
            "filters": request.filters.model_dump() if request.filters else None,
            "data": {},
        }

    def _generate_csv_report(self, request: ReportRequest) -> str:
        """Generate CSV report content."""
        return "metric,value\ntemplate_id,{}\ngenerated_at,{}\n".format(
            request.template_id, datetime.now(timezone.utc).isoformat()
        )

    def list_reports(
        self, page: int = 1, page_size: int = 50
    ) -> Dict[str, Any]:
        """List generated reports with pagination."""
        all_reports = list(self._reports.values())
        start = (page - 1) * page_size
        end = start + page_size

        return {
            "reports": all_reports[start:end],
            "total": len(all_reports),
            "has_next": end < len(all_reports),
        }

    def get_report(self, report_id: str) -> Optional[ReportResponse]:
        """Get a specific report by ID."""
        return self._reports.get(report_id)

    def get_report_progress(self, report_id: str) -> Optional[ReportProgress]:
        """Get report generation progress."""
        return self._progress.get(report_id)

    def delete_report(self, report_id: str) -> bool:
        """Delete a report and its files."""
        if report_id not in self._reports:
            return False

        report = self._reports[report_id]
        if report.file_path:
            file_path = Path(report.file_path)
            if file_path.exists():
                file_path.unlink()

        del self._reports[report_id]
        if report_id in self._progress:
            del self._progress[report_id]

        return True

    def cleanup_old_reports(self, max_age_days: int = 7) -> int:
        """Clean up reports older than specified days."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
        removed = 0

        for report_id in list(self._reports.keys()):
            report = self._reports[report_id]
            if report.created_at < cutoff:
                self.delete_report(report_id)
                removed += 1

        return removed
