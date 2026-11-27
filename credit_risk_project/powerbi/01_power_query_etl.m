// =====================================================================================
// POWER QUERY (M) ETL — paste each query into Home > Transform data > New Source > Blank Query > Advanced Editor
// FIRST create a parameter:  Manage Parameters > New  Name: DataFolder  Type: Text
//   Current value e.g.  C:\credit_risk_project\data\processed\powerbi\
// =====================================================================================

// ---------- Query: fact_loans ----------
let
    Source   = Csv.Document(File.Contents(DataFolder & "fact_loans.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed    = Table.TransformColumnTypes(Promoted, {
        {"loan_id", type text}, {"issue_date", type date}, {"loan_amount", type number}, {"term_months", Int64.Type},
        {"term_label", type text}, {"interest_rate", type number}, {"annual_income", type number}, {"dti", type number},
        {"dti_band", type text}, {"credit_score", type number}, {"credit_band", type text}, {"income_band", type text},
        {"credit_history_years", type number}, {"employment_length_years", type number}, {"loan_to_income", type number},
        {"home_ownership", type text}, {"purpose", type text}, {"loan_status", type text}, {"vintage_year", Int64.Type},
        {"vintage_quarter", type text}, {"split", type text}, {"is_default", type number}, {"is_charged_off", Int64.Type},
        {"exposure_flag_active", Int64.Type}, {"pd_score", type number}, {"risk_band", type text}, {"predicted_decline", Int64.Type}
    }, "en-US"),
    // is_default stays NULL (blank) for loans without a complete 24-month window: do NOT replace with 0
    NoDupes  = Table.Distinct(Typed, {"loan_id"})
in
    NoDupes

// ---------- Query: dim_date ----------
let
    Source = Csv.Document(File.Contents(DataFolder & "dim_date.csv"), [Delimiter=",", Encoding=65001]),
    P      = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    T      = Table.TransformColumnTypes(P, {{"Date", type date}, {"Year", Int64.Type}, {"Quarter", type text},
                {"MonthNumber", Int64.Type}, {"MonthName", type text}, {"YearMonth", type text}, {"YearQuarter", type text}}, "en-US")
in T

// ---------- Query: dim_purpose ----------
let
    Source = Csv.Document(File.Contents(DataFolder & "dim_purpose.csv"), [Delimiter=",", Encoding=65001]),
    P      = Table.PromoteHeaders(Source, [PromoteAllScalars=true])
in P

// ---------- Query: dim_risk_band ----------
let
    Source = Csv.Document(File.Contents(DataFolder & "dim_risk_band.csv"), [Delimiter=",", Encoding=65001]),
    P      = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    T      = Table.TransformColumnTypes(P, {{"sort_order", Int64.Type}, {"pd_from", type number}, {"pd_to", type number}}, "en-US")
in T

// ---------- Queries: model_comparison, threshold_tradeoff, feature_importance, calibration ----------
// Same pattern for each file (rename the query and file name). Set numeric columns to "Decimal number".
let
    Source = Csv.Document(File.Contents(DataFolder & "threshold_tradeoff.csv"), [Delimiter=",", Encoding=65001]),
    P      = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    T      = Table.TransformColumnTypes(P, List.Transform(Table.ColumnNames(P), each {_, type number}), "en-US")
in T
