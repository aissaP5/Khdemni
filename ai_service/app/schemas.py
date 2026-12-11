from typing import List, Optional, Dict
from pydantic import BaseModel, Field, field_validator, model_validator


class HealthResponse(BaseModel):
    status: str
    service: str = "khdemni-ai"
    provider: str
    api_key_configured: bool
    model_name: str
    version: str


class ExtractedProfileInfo(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    current_role: Optional[str] = None
    education: Optional[str] = None
    experience_years: Optional[float] = None
    languages: Optional[str] = None
    professional_summary: Optional[str] = None


class ExtractCVResponse(BaseModel):
    success: bool
    raw_text: str
    word_count: int
    char_count: int
    file_type: str
    message: Optional[str] = None
    extracted_profile: Optional[ExtractedProfileInfo] = None
    external_ai_used: bool = False
    privacy_notice: Optional[str] = None


class SkillTaxonomyItem(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    category: Optional[str] = "technical"
    synonyms: List[str] = Field(default_factory=list)


class ExtractSkillsRequest(BaseModel):
    text: str = Field(..., max_length=100000)
    known_skills: Optional[List[SkillTaxonomyItem]] = None


class ExtractedSkillItem(BaseModel):
    skill_name: str
    category: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    matched_text: str
    justification_excerpt: str = ""
    detection_source: str = "taxonomy"


class ExtractSkillsResponse(BaseModel):
    detected_skills: List[ExtractedSkillItem]
    total_found: int
    analysis_mode: str = "taxonomy_only"
    external_ai_used: bool = False


class SemanticSimilarityRequest(BaseModel):
    text_a: str = Field(..., max_length=15000)
    text_b: str = Field(..., max_length=15000)


class SemanticSimilarityResponse(BaseModel):
    similarity: float = Field(..., ge=0.0, le=1.0)
    normalized_percentage: float = Field(..., ge=0.0, le=100.0)
    analysis_mode: str
    external_ai_used: bool = False
    mode_notice: Optional[str] = None


class CandidateBatchItem(BaseModel):
    candidate_id: int
    summary_text: str = Field(..., max_length=10000)
    skills: List[str] = Field(default_factory=list)


class BatchSimilarityRequest(BaseModel):
    job_id: int
    job_profile_text: str = Field(..., max_length=15000)
    candidates: List[CandidateBatchItem] = Field(..., max_length=100)


class BatchSimilarityResultItem(BaseModel):
    candidate_id: int
    similarity: float = Field(..., ge=0.0, le=1.0)
    normalized_percentage: float = Field(..., ge=0.0, le=100.0)
    analysis_mode: str = "lexical_fallback"


class BatchSimilarityResponse(BaseModel):
    job_id: int
    results: List[BatchSimilarityResultItem]
    analysis_mode: str = "lexical_fallback"
    external_ai_used: bool = False


class SkillRequirementItem(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    is_required: bool = True
    weight: float = Field(default=1.0, ge=0.1, le=10.0)
    expected_level: int = Field(default=3, ge=1, le=5)
    synonyms: List[str] = Field(default_factory=list)


class CandidateSkillItem(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    level: int = Field(..., ge=1, le=5)
    experience_years: float = Field(default=0.0, ge=0.0, le=60.0)


class MatchWeights(BaseModel):
    skill_weight: float = Field(default=0.70, ge=0.0, le=1.0)
    semantic_weight: float = Field(default=0.20, ge=0.0, le=1.0)
    experience_weight: float = Field(default=0.10, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_positive_sum(self) -> "MatchWeights":
        total = self.skill_weight + self.semantic_weight + self.experience_weight
        if total <= 0.0:
            raise ValueError("The sum of matching weights must be strictly positive.")
        return self


class MatchExplainRequest(BaseModel):
    job_title: str = Field(..., max_length=300)
    job_description: str = Field(default="", max_length=15000)
    required_experience_years: float = Field(default=1.0, ge=0.0, le=60.0)
    skills_requirements: List[SkillRequirementItem]
    candidate_id: int
    candidate_reference: str = Field(default="", max_length=120)
    candidate_summary: str = Field(default="", max_length=10000)
    candidate_experience_years: float = Field(default=0.0, ge=0.0, le=60.0)
    candidate_skills: List[CandidateSkillItem]
    weights: Optional[MatchWeights] = None

    @field_validator("candidate_summary")
    @classmethod
    def strip_summary(cls, v: str) -> str:
        return (v or "").strip()


class SkillMatchDetail(BaseModel):
    skill_name: str
    status: str  # "matching", "related", "missing"
    is_required: bool
    importance_weight: float
    candidate_level: Optional[int] = None
    expected_level: int
    similarity_score: float = Field(..., ge=0.0, le=1.0)
    notes: str


class MatchExplainResponse(BaseModel):
    candidate_id: int
    overall_score: float = Field(..., ge=0.0, le=100.0)
    skill_score: float = Field(..., ge=0.0, le=100.0)
    semantic_score: float = Field(..., ge=0.0, le=100.0)
    experience_score: float = Field(..., ge=0.0, le=100.0)
    matching_skills: List[str]
    related_skills: List[str]
    missing_required_skills: List[str]
    missing_preferred_skills: List[str]
    skill_details: List[SkillMatchDetail]
    factual_summary: str
    hr_verification_notes: List[str]
    weights_applied: Dict[str, float]
    analysis_mode: str = "lexical_fallback"
    external_ai_used: bool = False
    mode_notice: str = ""
    disclaimer: str = (
        "Score consultatif d'adéquation technique uniquement (ne constitue pas une probabilité d'embauche). "
        "Toute décision finale relève exclusivement du recruteur humain."
    )
    algorithm_version: str = "khdemni-v1.1-hybrid"
