export default function handleDownloadJson(report) {
  if (!report?.data) return;

  const blob = new Blob([JSON.stringify(report.data, null, 2)], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob);

  const a = document.createElement("a");
  a.href = url;
  a.download = report.file || "report.json";
  a.click();

  URL.revokeObjectURL(url);
}
