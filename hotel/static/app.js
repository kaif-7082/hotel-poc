async function loadSummary() {
  const res = await fetch("/api/summary");
  const data = await res.json();

  document.getElementById("kpi-total").textContent = data.total_reviews;
  document.getElementById("kpi-average").textContent = data.average_rating;
  document.getElementById("ai-insights").textContent = data.ai_insights;

  const sentimentList = document.getElementById("kpi-sentiment");
  sentimentList.innerHTML = "";
  Object.entries(data.by_sentiment).forEach(([label, count]) => {
    const li = document.createElement("li");
    li.textContent = `${label}: ${count}`;
    li.className = `pill pill-${label}`;
    sentimentList.appendChild(li);
  });

  const platformList = document.getElementById("kpi-platform");
  platformList.innerHTML = "";
  Object.entries(data.by_platform).forEach(([label, count]) => {
    const li = document.createElement("li");
    li.textContent = `${label}: ${count}`;
    li.className = "pill";
    platformList.appendChild(li);
  });
}

async function loadReviews() {
  const platform = document.getElementById("filter-platform").value;
  const sentiment = document.getElementById("filter-sentiment").value;

  const params = new URLSearchParams();
  if (platform) params.append("platform", platform);
  if (sentiment) params.append("sentiment", sentiment);

  const res = await fetch(`/api/reviews?${params.toString()}`);
  const data = await res.json();

  const tbody = document.getElementById("reviews-body");
  tbody.innerHTML = "";

  data.forEach((review) => {
    const tr = document.createElement("tr");

    const tdPlatform = document.createElement("td");
    tdPlatform.textContent = review.platform;

    const tdRating = document.createElement("td");
    tdRating.textContent = review.rating.toFixed(1);

    const tdSentiment = document.createElement("td");
    tdSentiment.textContent = review.sentiment;
    tdSentiment.className = `pill pill-${review.sentiment}`;

    const tdDate = document.createElement("td");
    tdDate.textContent = new Date(review.created_at).toLocaleString();

    const tdText = document.createElement("td");
    tdText.textContent = review.text;

    tr.appendChild(tdPlatform);
    tr.appendChild(tdRating);
    tr.appendChild(tdSentiment);
    tr.appendChild(tdDate);
    tr.appendChild(tdText);

    tbody.appendChild(tr);
  });
}

document.addEventListener("DOMContentLoaded", () => {
  loadSummary();
  loadReviews();

  document
    .getElementById("filter-platform")
    .addEventListener("change", loadReviews);
  document
    .getElementById("filter-sentiment")
    .addEventListener("change", loadReviews);
});

