/** Tipos del contrato de la API. Se generan desde OpenAPI (`npm run types:api`). */
import type { components } from "./api.generated";

type Schemas = components["schemas"];

export type Team = Schemas["Team"];
export type Dashboard = Schemas["Dashboard"];
export type Squad = Schemas["Squad"];
export type PlayerSummary = Schemas["PlayerSummary"];
export type MetricReading = Schemas["MetricReading"];
export type Alert = Schemas["Alert"];
export type Signal = Schemas["Signal"];
export type AlertList = Schemas["AlertList"];
export type PlayerProfile = Schemas["PlayerProfile"];
export type PlayerSeries = Schemas["PlayerSeries"];
export type SeriesPoint = Schemas["SeriesPoint"];
export type Timeline = Schemas["Timeline"];
export type TimelineEvent = Schemas["TimelineEvent"];
export type InjuryHistory = Schemas["InjuryHistory"];
export type Meta = Schemas["Meta"];
export type TeamMetric = Schemas["TeamMetric"];
export type TeamTrendPoint = Schemas["TeamTrendPoint"];
export type AttentionLevel = PlayerSummary["attention_level"];
export type Condition = PlayerSummary["condition"];
export type PlayerPrediction = Schemas["PlayerPrediction"];
export type MonitoringProfile = Schemas["MonitoringProfile"];
export type Questionnaire = Schemas["Questionnaire"];
export type PlayerInfo = Schemas["PlayerInfo"];
export type PredictionHistory = Schemas["PredictionHistory"];
export type Backtest = Schemas["Backtest"];
export type FollowUpSummary = Schemas["FollowUpSummary"];
export type LoadSummary = Schemas["LoadSummary"];
export type LoadMetric = Schemas["LoadMetric"];
export type AlertAction = Schemas["AlertAction"];
export type AlertActionIn = Schemas["AlertActionIn"];
export type PredictionsOverview = Schemas["PredictionsOverview"];
export type ModelCard = Schemas["ModelCard"];
export type PredictionRanking = Schemas["PredictionRanking"];
export type RankingRow = Schemas["RankingRow"];
