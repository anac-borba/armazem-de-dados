using Microsoft.AnalysisServices.Tabular;

var modelo = TmdlSerializer.DeserializeDatabaseFromFolder(args[0]).Model;
var erros = new List<string>();
foreach (var r in modelo.Relationships.OfType<SingleColumnRelationship>())
{
    if (r.FromColumn is null || r.ToColumn is null) erros.Add($"ligação {r.Name} aponta para uma coluna que não existe");
    else if (r.FromColumn.DataType != r.ToColumn.DataType) erros.Add($"{r.FromTable.Name}.{r.FromColumn.Name} e {r.ToTable.Name}.{r.ToColumn.Name} têm tipos diferentes");
}
var validacao = modelo.Validate();
foreach (var e in validacao.Errors) erros.Add(e.Message);
foreach (var e in erros) Console.Error.WriteLine(e);
Console.WriteLine($"{modelo.Tables.Count} tabelas, {modelo.Relationships.Count} ligações, {modelo.Tables.Sum(t => t.Measures.Count)} medidas lidas pela biblioteca da Microsoft");
return erros.Count == 0 ? 0 : 1;
