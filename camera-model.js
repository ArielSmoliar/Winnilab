"use strict";
const samples = ["I prefer a tiny lightweight camera for travel.", "I want to take photos of birds very far away."];
const prices = {Pocket: 90, Zoom: 170};
const makePrompt = request => "Classify the customer request as Pocket or Zoom. Write one word. Examples: Small camera for traveling => Pocket. Lightweight camera to carry in my handbag => Pocket. Photograph distant wildlife => Zoom. Pictures of birds far away => Zoom. Request: REQUEST =>".replace("REQUEST", () => request.trim());
function parseChoice(text) {
  return /^(pocket|zoom)[.!]?$/i.test(text) ? (/^pocket/i.test(text) ? "Pocket" : "Zoom") : "";
}
