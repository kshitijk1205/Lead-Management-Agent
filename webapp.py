# webapp.py — AlphaBuild Architectural Task Workspace (Auto-Logo + Hero Pulse Banner)
import glob
import json
import mimetypes
import os
import sys
import webbrowser
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

import config
import sheets
import parser
import followup

PORT = 8080


def _find_logo_file() -> str | None:
    """Automatically finds any logo image file placed in the Lead Manager folder."""
    patterns = [
        "logo.*",
        "*logo*.*",
        "alphabuild*.*",
        "*.png",
        "*.jpg",
        "*.jpeg",
        "*.svg",
        "*.webp",
    ]
    for pat in patterns:
        matches = glob.glob(os.path.join(BASE_DIR, pat))
        for m in matches:
            ext = os.path.splitext(m)[1].lower()
            if ext in {".png", ".jpg", ".jpeg", ".svg", ".webp", ".gif"}:
                return m
    return None


def _enrich_leads(leads: list[dict]) -> list[dict]:
    today = datetime.today().replace(hour=0, minute=0, second=0, microsecond=0)
    excluded = {"NDA Signed", "Lost", "Dormant"}
    enriched = []

    for l in leads:
        item = dict(l)
        due_str = str(item.get("Follow-up Due Date", "")).strip()
        stage = str(item.get("Stage", "")).strip()
        try:
            due_dt = datetime.strptime(due_str, config.DATE_FORMAT).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            diff_days = (today - due_dt).days
        except Exception:
            diff_days = -99

        is_actionable = stage not in excluded and diff_days >= 0
        item["_days_overdue"] = diff_days
        item["_needs_followup"] = is_actionable

        if not str(item.get("Draft Message", "")).strip():
            d = (
                followup.draft_initial_response(item)
                if stage == "New Inquiry"
                else followup.draft_followup(item)
            )
            full_msg = (
                f"Subject: {d['subject']}\n\n{draft_body(d)}"
                if d.get("subject")
                else draft_body(d)
            )
            item["Draft Message"] = full_msg

        enriched.append(item)

    enriched.sort(
        key=lambda x: (
            0 if x["_needs_followup"] else 1,
            -x["_days_overdue"],
        )
    )
    return enriched


def draft_body(d: dict) -> str:
    return d.get("message", "")


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AlphaBuild Consultants — Lead & Follow-up Command Center</title>
  <script src="https://unpkg.com/vue@3/dist/vue.global.prod.js"></script>
  <script src="https://cdn.tailwindcss.com"></script>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <style>
    :root {
      --ab-orange: #E8470A;
      --ab-dark: #121316;
      --ab-bg: #E4E2DC;
    }
    body {
      font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
      background-color: #E2E0D8; background-image: radial-gradient(at 15% 10%, rgba(232, 71, 10, 0.08) 0px, transparent 45%), radial-gradient(at 85% 20%, rgba(30, 41, 59, 0.08) 0px, transparent 50%), radial-gradient(#C8C5BC 1px, transparent 1px); background-size: 100% 100%, 100% 100%, 24px 24px; background-attachment: fixed;
      color: var(--ab-dark);
      -webkit-font-smoothing: antialiased;
    }
    .hero-banner {
      background: linear-gradient(135deg, #141519 0%, #1E2028 60%, #291A14 100%);
      position: relative;
      overflow: hidden;
    }
    .hero-banner::before {
      content: "";
      position: absolute;
      inset: 0;
      background-image:
        linear-gradient(to right, rgba(255,255,255,0.03) 1px, transparent 1px),
        linear-gradient(to bottom, rgba(255,255,255,0.03) 1px, transparent 1px);
      background-size: 32px 32px;
      pointer-events: none;
    }
    .fade-enter-active, .fade-leave-active {
      transition: all 0.24s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .fade-enter-from, .fade-leave-to {
      opacity: 0;
      transform: translateY(6px);
    }
    .task-card {
      transition: all 0.18s ease;
    }
    .task-card:hover {
      transform: translateY(-1px);
      box-shadow: 0 8px 24px -6px rgba(20, 20, 19, 0.07);
    }
    textarea:focus, input:focus, select:focus {
      outline: none;
    }
  </style>
</head>
<body class="min-h-screen pb-16">
  <div id="app" class="max-w-4xl mx-auto px-6 pt-7">

    <!-- TOP NAVIGATION BAR WITH AUTO-DETECTED ALPHABUILD LOGO -->
    <header class="flex items-center justify-between bg-[#F7F6F2]/90 backdrop-blur-md px-6 py-3.5 rounded-2xl shadow-sm border border-stone-200/80">
      <div class="flex items-center gap-3.5">
        <img
          v-if="hasLogo"
          src="/logo"
          @error="hasLogo = false"
          alt="AlphaBuild Logo"
          class="h-10 w-auto object-contain rounded-lg"
        />
        <div
          v-else
          class="w-10 h-10 rounded-xl bg-[#E8470A] flex items-center justify-center text-white font-extrabold text-sm tracking-wider shadow-sm"
        >
          AB
        </div>
        <div>
          <div class="flex items-center gap-2">
            <span class="font-bold text-base tracking-tight text-stone-900">AlphaBuild Consultants</span>
            <span class="text-[11px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded-md bg-orange-500/10 text-[#E8470A]">Pune • Global</span>
          </div>
          <p class="text-xs text-stone-500">Structural Engineering & BIM Follow-up Assistant</p>
        </div>
      </div>

      <!-- Navigation Pills -->
      <div class="flex items-center gap-1.5 bg-stone-100 p-1 rounded-xl border border-stone-200/60 text-xs font-semibold">
        <button
          @click="view = 'today'"
          :class="view === 'today' ? 'bg-white text-stone-900 shadow-sm' : 'text-stone-500 hover:text-stone-900'"
          class="px-3.5 py-2 rounded-lg transition flex items-center gap-1.5"
        >
          <span class="w-2 h-2 rounded-full bg-[#E8470A]"></span>
          Today's Queue ({{ dueLeads.length }})
        </button>
        <button
          @click="view = 'all'"
          :class="view === 'all' ? 'bg-white text-stone-900 shadow-sm' : 'text-stone-500 hover:text-stone-900'"
          class="px-3.5 py-2 rounded-lg transition"
        >
          All Pipeline ({{ leads.length }})
        </button>
      </div>
    </header>

    <!-- ELEMENT 1: ARCHITECTURAL COMMAND HERO BANNER (Breaks the white/beige monotony) -->
    <section class="hero-banner rounded-3xl p-7 mt-6 text-white shadow-lg">
      <div class="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div class="space-y-2 max-w-lg">
          <div class="inline-flex items-center gap-2 text-xs font-medium text-orange-300 bg-orange-500/15 border border-orange-500/25 px-3 py-1 rounded-full">
            <span>⚡ Daily Founder Briefing</span>
            <span>•</span>
            <span>{{ todayFormatted }}</span>
          </div>
          <h1 class="text-2xl md:text-3xl font-bold tracking-tight text-white">
            {{ dueLeads.length > 0 ? `Ajinkya, ${dueLeads.length} client follow-ups need your review.` : 'All client follow-ups are complete for today!' }}
          </h1>
          <p class="text-xs md:text-sm text-stone-300/90 leading-relaxed">
            Every overdue quotation and inquiry below already has a tailored WhatsApp or Email message drafted. Just click a client, review, and hit copy.
          </p>
        </div>

        <!-- Live Mini Telemetry Cards inside the Dark Hero -->
        <div class="grid grid-cols-3 gap-3 shrink-0">
          <div class="bg-white/5 backdrop-blur-md border border-white/10 rounded-2xl p-3.5 text-center min-w-[96px]">
            <div class="text-2xl font-extrabold text-[#FF6B35]">{{ dueLeads.length }}</div>
            <div class="text-[11px] text-stone-300 mt-0.5 font-medium">Due Today</div>
          </div>
          <div class="bg-white/5 backdrop-blur-md border border-white/10 rounded-2xl p-3.5 text-center min-w-[96px]">
            <div class="text-2xl font-extrabold text-white">{{ intlCount }}</div>
            <div class="text-[11px] text-stone-300 mt-0.5 font-medium">Global Leads</div>
          </div>
          <div class="bg-white/5 backdrop-blur-md border border-white/10 rounded-2xl p-3.5 text-center min-w-[96px]">
            <div class="text-2xl font-extrabold text-emerald-400">{{ fastTrackCount }}</div>
            <div class="text-[11px] text-stone-300 mt-0.5 font-medium">Fast-Track</div>
          </div>
        </div>
      </div>

      <!-- Quick Intake Omni-Bar embedded right inside the Hero bottom -->
      <div class="relative z-10 mt-6 bg-white rounded-2xl p-2 shadow-md">
        <div class="flex items-center gap-3 px-3 py-1">
          <span class="w-6 h-6 rounded-lg bg-orange-500/10 text-[#E8470A] flex items-center justify-center font-bold text-sm shrink-0">+</span>
          <input
            v-model="newInquiryText"
            @focus="showAddOptions = true"
            @keyup.enter="addNewInquiry"
            type="text"
            placeholder="Paste any raw WhatsApp or Email inquiry here to extract scope & auto-draft first reply..."
            class="w-full text-sm text-stone-800 placeholder-stone-400 bg-transparent py-1.5"
          />
          <button
            @click="showAddOptions = !showAddOptions"
            v-if="!newInquiryText.trim()"
            class="text-xs text-stone-500 hover:text-stone-900 bg-stone-100 hover:bg-stone-200/70 px-3 py-1.5 rounded-xl font-medium transition shrink-0"
          >
            Try Sample
          </button>
          <button
            v-if="newInquiryText.trim()"
            @click="addNewInquiry"
            :disabled="isSubmitting"
            class="bg-[#E8470A] hover:bg-[#d13d06] text-white text-xs font-semibold px-4 py-2 rounded-xl transition shrink-0 shadow-sm"
          >
            {{ isSubmitting ? 'Extracting...' : 'Add & Draft Reply →' }}
          </button>
        </div>

        <div v-if="showAddOptions" class="flex items-center justify-between px-3 pt-2 pb-1 mt-1 border-t border-stone-100 text-xs text-stone-500">
          <div class="flex items-center gap-2 flex-wrap">
            <span class="text-stone-400">1-Click Demo Samples:</span>
            <button @click="fillSample('india')" class="bg-stone-100 hover:bg-orange-50 hover:text-[#E8470A] text-stone-700 px-2.5 py-1 rounded-lg font-medium transition">
              💬 Nagpur Commercial (WhatsApp)
            </button>
            <button @click="fillSample('uk')" class="bg-stone-100 hover:bg-orange-50 hover:text-[#E8470A] text-stone-700 px-2.5 py-1 rounded-lg font-medium transition">
              ✉️ London 310 MT Steel (Email)
            </button>
          </div>
          <button @click="showAddOptions = false" class="text-stone-400 hover:text-stone-600">✕</button>
        </div>
      </div>
    </section>

    <!-- ELEMENT 2: INTERACTIVE PIPELINE STAGE PILLS & SEARCH BAR -->
    <section class="mt-6 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
      <div class="flex items-center gap-1.5 overflow-x-auto pb-1">
        <button
          @click="regionFilter = 'ALL'"
          :class="regionFilter === 'ALL' ? 'bg-stone-900 text-white' : 'bg-white text-stone-600 hover:bg-stone-200/60 border border-stone-200/80'"
          class="text-xs font-semibold px-3.5 py-1.5 rounded-full transition shrink-0"
        >
          All Regions
        </button>
        <button
          @click="regionFilter = 'INDIA'"
          :class="regionFilter === 'INDIA' ? 'bg-stone-900 text-white' : 'bg-white text-stone-600 hover:bg-stone-200/60 border border-stone-200/80'"
          class="text-xs font-semibold px-3.5 py-1.5 rounded-full transition shrink-0"
        >
          🇮🇳 India (WhatsApp)
        </button>
        <button
          @click="regionFilter = 'INTL'"
          :class="regionFilter === 'INTL' ? 'bg-stone-900 text-white' : 'bg-white text-stone-600 hover:bg-stone-200/60 border border-stone-200/80'"
          class="text-xs font-semibold px-3.5 py-1.5 rounded-full transition shrink-0"
        >
          🌍 International (Email)
        </button>
      </div>

      <div class="relative">
        <input
          v-model="searchQuery"
          type="text"
          placeholder="Search client, city, or service..."
          class="bg-white border border-stone-200/90 rounded-full text-xs text-stone-800 placeholder-stone-400 pl-3.5 pr-8 py-1.5 w-full sm:w-56 shadow-sm"
        />
        <span v-if="searchQuery" @click="searchQuery = ''" class="absolute right-3 top-1.5 text-xs text-stone-400 cursor-pointer hover:text-stone-700">✕</span>
      </div>
    </section>

    <!-- MAIN TASK CARDS (Clean Elevated Cards instead of plain beige rows) -->
    <main class="mt-5 space-y-3" v-if="view === 'today'">
      <div v-if="filteredDueLeads.length === 0" class="bg-white rounded-2xl p-12 text-center border border-stone-200/80 shadow-sm">
        <div class="w-12 h-12 rounded-full bg-emerald-500/10 text-emerald-600 flex items-center justify-center mx-auto text-lg font-bold mb-3">✓</div>
        <p class="text-base font-bold text-stone-800">No pending follow-ups in this view</p>
        <p class="text-xs text-stone-500 mt-1">Switch to "All Pipeline" at the top right to browse all {{ leads.length }} clients.</p>
      </div>

      <div
        v-for="lead in filteredDueLeads"
        :key="lead['Lead ID']"
        :class="activeId === lead['Lead ID'] ? 'ring-2 ring-[#E8470A] border-transparent shadow-md' : 'border-stone-200/80'"
        class="task-card bg-[#F7F6F2] rounded-2xl border p-5 shadow-sm"
      >
        <!-- Card Header Row -->
        <div
          @click="toggleLead(lead['Lead ID'])"
          class="flex items-center justify-between cursor-pointer group"
        >
          <div class="flex items-center gap-4">
            <!-- Interactive Check Circle -->
            <div
              :class="activeId === lead['Lead ID'] ? 'border-[#E8470A] bg-[#E8470A] text-white' : 'border-stone-300 group-hover:border-[#E8470A] text-transparent'"
              class="w-6 h-6 rounded-full border-2 transition flex items-center justify-center text-xs font-bold shrink-0"
            >
              ✓
            </div>

            <div>
              <div class="flex flex-wrap items-center gap-2">
                <span class="font-bold text-base text-stone-900 group-hover:text-[#E8470A] transition">
                  {{ lead['Name'] }}
                </span>
                <span class="text-xs font-medium text-stone-500">• {{ lead['Company'] }}</span>
                <span class="text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-stone-100 text-stone-700">
                  {{ lead['Stage'] }}
                </span>
                <span v-if="String(lead['Is Fasttrack']).toLowerCase() === 'yes'" class="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-orange-500/10 text-[#E8470A]">
                  ⚡ Urgent
                </span>
              </div>
              <p class="text-xs text-stone-500 mt-1">
                <strong class="text-stone-700">{{ lead['Services Requested'] }}</strong> ({{ lead['Project Size'] }} • {{ lead['Design Code'] }} code) — {{ lead['Region'] }} via {{ lead['Source'] }}
              </p>
            </div>
          </div>

          <div class="flex items-center gap-3 shrink-0">
            <span class="text-xs font-semibold px-3 py-1 rounded-full bg-orange-500/10 text-[#E8470A]">
              {{ lead._days_overdue > 0 ? `${lead._days_overdue}d overdue` : 'Due today' }}
            </span>
            <span class="text-stone-400 text-xs">{{ activeId === lead['Lead ID'] ? '▲' : '▼' }}</span>
          </div>
        </div>

        <!-- Expandable Message Drawer -->
        <transition name="fade">
          <div v-if="activeId === lead['Lead ID']" class="mt-5 pt-4 border-t border-stone-100">
            <div class="flex flex-wrap items-center justify-between gap-2 text-xs text-stone-500 mb-3">
              <div>
                <span v-if="lead['Missing Inputs']" class="text-[#E8470A] font-medium">
                  ⚠️ Missing Document: {{ lead['Missing Inputs'] }} (Automatically requested below)
                </span>
                <span v-else class="text-stone-500">
                  ✓ All primary project details on file
                </span>
              </div>
              <button @click.stop="reDraft(lead)" class="text-stone-600 hover:text-[#E8470A] font-medium underline underline-offset-2">
                {{ isRedrafting ? 'Rewriting...' : '↻ Rewrite message with AI' }}
              </button>
            </div>

            <textarea
              v-model="lead['Draft Message']"
              rows="5"
              class="w-full text-sm text-stone-800 leading-relaxed bg-[#F8F7F4] p-4 rounded-xl border border-stone-200/90 focus:border-[#E8470A] resize-none"
            ></textarea>

            <div class="flex flex-wrap items-center justify-between gap-3 mt-3">
              <span class="text-xs text-stone-400">
                Last contact: {{ lead['Last Contact Date'] }} • Follow-ups sent: {{ lead['Follow-up Count'] }}
              </span>

              <div class="flex items-center gap-2.5">
                <button
                  @click.stop="copyOnly(lead)"
                  class="text-xs font-semibold text-stone-600 hover:text-stone-900 bg-stone-100 hover:bg-stone-200/70 px-3.5 py-2.5 rounded-xl transition"
                >
                  Copy Text Only
                </button>
                <button
                  @click.stop="completeFollowup(lead)"
                  class="bg-[#E8470A] hover:bg-[#d13d06] text-white text-xs font-semibold px-5 py-2.5 rounded-xl shadow-sm transition active:scale-95"
                >
                  ✓ Copy Message & Complete Follow-up
                </button>
              </div>
            </div>
          </div>
        </transition>
      </div>
    </main>

    <!-- ALL PIPELINE VIEW -->
    <main class="mt-5 space-y-2.5" v-if="view === 'all'">
      <div
        v-for="lead in filteredAllLeads"
        :key="lead['Lead ID']"
        class="task-card bg-white rounded-2xl border border-stone-200/80 p-4 shadow-sm"
      >
        <div @click="toggleLead(lead['Lead ID'])" class="flex items-center justify-between cursor-pointer group">
          <div>
            <div class="flex items-center gap-2.5">
              <span class="text-xs font-mono text-stone-400">{{ lead['Lead ID'] }}</span>
              <span class="font-bold text-sm text-stone-900 group-hover:text-[#E8470A] transition">{{ lead['Name'] }}</span>
              <span class="text-xs text-stone-400">• {{ lead['Company'] }} ({{ lead['Region'] }})</span>
            </div>
            <p class="text-xs text-stone-500 mt-0.5">{{ lead['Services Requested'] }} — {{ lead['Project Size'] }}</p>
          </div>

          <div class="flex items-center gap-3" @click.stop>
            <select
              v-model="lead['Stage']"
              @change="updateStage(lead)"
              class="text-xs font-semibold text-stone-700 bg-stone-100 border border-stone-200 rounded-xl px-3 py-1.5 cursor-pointer hover:border-stone-400"
            >
              <option v-for="s in stages" :key="s" :value="s">{{ s }}</option>
            </select>
          </div>
        </div>

        <transition name="fade">
          <div v-if="activeId === lead['Lead ID']" class="mt-4 pt-3 border-t border-stone-100 space-y-3">
            <p class="text-xs text-stone-500">
              <strong class="text-stone-700">Original Inquiry:</strong> "{{ lead['Raw Inquiry Text'] }}"
            </p>
            <textarea
              v-model="lead['Draft Message']"
              rows="4"
              class="w-full text-sm text-stone-800 bg-[#F8F7F4] p-3.5 rounded-xl border border-stone-200/80 resize-none"
            ></textarea>
            <div class="flex justify-end gap-2.5">
              <button @click="copyOnly(lead)" class="text-xs font-semibold text-stone-600 bg-stone-100 px-3.5 py-2 rounded-xl">
                Copy Message
              </button>
              <button @click="completeFollowup(lead)" class="bg-[#E8470A] text-white text-xs font-semibold px-4 py-2 rounded-xl">
                ✓ Copy & Mark Contacted Today
              </button>
            </div>
          </div>
        </transition>
      </div>
    </main>

    <!-- TOAST NOTIFICATION -->
    <transition name="fade">
      <div
        v-if="toast"
        class="fixed bottom-6 left-1/2 -translate-x-1/2 bg-stone-900 text-white text-xs font-semibold px-5 py-3 rounded-full shadow-xl z-50"
      >
        {{ toast }}
      </div>
    </transition>

  </div>

  <script>
    const { createApp } = Vue;

    createApp({
      data() {
        return {
          hasLogo: true,
          view: 'today',
          regionFilter: 'ALL',
          searchQuery: '',
          leads: [],
          activeId: null,
          newInquiryText: '',
          showAddOptions: false,
          isSubmitting: false,
          isRedrafting: false,
          toast: '',
          todayFormatted: new Date().toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' }),
          stages: [
            "New Inquiry", "Qualified", "Quotation Sent",
            "Follow-up 1", "Follow-up 2", "Negotiation",
            "NDA Signed", "Dormant", "Lost"
          ]
        };
      },
      computed: {
        dueLeads() {
          return this.leads.filter(l => l._needs_followup);
        },
        intlCount() {
          return this.leads.filter(l => l['Region'] && l['Region'] !== 'India').length;
        },
        fastTrackCount() {
          return this.leads.filter(l => String(l['Is Fasttrack']).toLowerCase() === 'yes').length;
        },
        filteredDueLeads() {
          return this.applyFilters(this.dueLeads);
        },
        filteredAllLeads() {
          return this.applyFilters(this.leads);
        }
      },
      methods: {
        applyFilters(list) {
          return list.filter(l => {
            if (this.regionFilter === 'INDIA' && l['Region'] !== 'India') return false;
            if (this.regionFilter === 'INTL' && l['Region'] === 'India') return false;
            if (this.searchQuery.trim()) {
              const q = this.searchQuery.toLowerCase();
              const blob = `${l['Name']} ${l['Company']} ${l['Services Requested']} ${l['Region']}`.toLowerCase();
              if (!blob.includes(q)) return false;
            }
            return true;
          });
        },
        notify(msg) {
          this.toast = msg;
          setTimeout(() => { this.toast = ''; }, 3000);
        },
        async loadLeads() {
          const res = await fetch('/api/leads');
          this.leads = await res.json();
          if (!this.activeId && this.dueLeads.length > 0) {
            this.activeId = this.dueLeads[0]['Lead ID'];
          }
        },
        toggleLead(id) {
          this.activeId = this.activeId === id ? null : id;
        },
        fillSample(type) {
          if (type === 'india') {
            this.newInquiryText = "Hi Ajinkya bhai, Vikram here from Deshmukh Infra Nagpur. Need RCC structural design for a commercial building, G+4 floors, around 12000 sqft. IS codes only. Need urgently in 3 weeks. When can you send quote?";
          } else {
            this.newInquiryText = "Hello AlphaBuild Team, I am David Miller from Skyline Steel Engineering Ltd in London. We require Steel Shop Drawings & Detailing for a 310 MT industrial warehouse in Manchester designed to Eurocode standards. Target delivery is 6 weeks.";
          }
        },
        async addNewInquiry() {
          if (!this.newInquiryText.trim()) return;
          this.isSubmitting = true;
          const res = await fetch('/api/add_lead', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ raw_text: this.newInquiryText })
          });
          const out = await res.json();
          this.newInquiryText = '';
          this.showAddOptions = false;
          this.isSubmitting = false;
          await this.loadLeads();
          this.view = 'all';
          this.activeId = out.lead_id;
          this.notify(`✨ Added ${out.name} — initial reply drafted below!`);
        },
        async copyOnly(lead) {
          await navigator.clipboard.writeText(lead['Draft Message'] || '');
          this.notify('📋 Message copied to clipboard');
        },
        async completeFollowup(lead) {
          await navigator.clipboard.writeText(lead['Draft Message'] || '');
          const res = await fetch('/api/mark_sent', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
              lead_id: lead['Lead ID'],
              draft_text: lead['Draft Message']
            })
          });
          const out = await res.json();
          await this.loadLeads();
          this.activeId = this.dueLeads.length > 0 ? this.dueLeads[0]['Lead ID'] : null;
          this.notify(`✓ Copied & completed! (${lead['Name']} moved to ${out.next_stage})`);
        },
        async updateStage(lead) {
          await fetch('/api/update_stage', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ lead_id: lead['Lead ID'], stage: lead['Stage'] })
          });
          this.notify(`Updated ${lead['Name']} to ${lead['Stage']}`);
          await this.loadLeads();
        },
        async reDraft(lead) {
          this.isRedrafting = true;
          const res = await fetch('/api/regenerate_draft', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ lead_id: lead['Lead ID'] })
          });
          const out = await res.json();
          lead['Draft Message'] = out.draft_text;
          this.isRedrafting = false;
          this.notify('✨ Fresh message drafted');
        }
      },
      mounted() {
        this.loadLeads();
      }
    }).mount('#app');
  </script>
</body>
</html>
"""


class RequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif parsed.path == "/logo":
            logo_path = _find_logo_file()
            if logo_path and os.path.exists(logo_path):
                mime, _ = mimetypes.guess_type(logo_path)
                with open(logo_path, "rb") as f:
                    data = f.read()
                self.send_response(200)
                self.send_header("Content-Type", mime or "image/png")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            else:
                self.send_error(404)
        elif parsed.path == "/api/leads":
            leads = sheets.get_all_leads()
            self._send_json(_enrich_leads(leads))
        else:
            self.send_error(404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        payload = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}

        if self.path == "/api/add_lead":
            raw_text = payload.get("raw_text", "")
            parsed = parser.parse_inquiry(raw_text, config.GEMINI_API_KEY)
            parsed["raw_inquiry"] = raw_text

            draft_obj = followup.draft_initial_response(parsed, config.GEMINI_API_KEY)
            full_msg = (
                f"Subject: {draft_obj['subject']}\n\n{draft_obj['message']}"
                if draft_obj.get("subject")
                else draft_obj.get("message", "")
            )
            parsed["draft_message"] = full_msg
            lead_id = sheets.add_lead(parsed)
            self._send_json({"lead_id": lead_id, "name": parsed.get("name")})

        elif self.path == "/api/mark_sent":
            lead_id = payload.get("lead_id")
            draft_text = payload.get("draft_text", "")
            lead = sheets.get_lead_by_id(lead_id) or {}
            curr_stage = str(lead.get("Stage", "Quotation Sent"))
            transitions = {
                "New Inquiry": "Qualified",
                "Qualified": "Quotation Sent",
                "Quotation Sent": "Follow-up 1",
                "Follow-up 1": "Follow-up 2",
            }
            next_stage = transitions.get(curr_stage, curr_stage)
            next_days = config.FOLLOWUP_RULES.get(next_stage, 5)
            today_str = datetime.today().strftime(config.DATE_FORMAT)
            next_due_str = (datetime.today() + timedelta(days=next_days)).strftime(config.DATE_FORMAT)
            curr_count = int(lead.get("Follow-up Count", 0) or 0)

            sheets.update_lead(
                lead_id,
                {
                    "Stage": next_stage,
                    "Last Contact Date": today_str,
                    "Follow-up Due Date": next_due_str,
                    "Follow-up Count": curr_count + 1,
                    "Draft Message": draft_text,
                },
            )
            self._send_json({"ok": True, "next_stage": next_stage, "next_due": next_due_str})

        elif self.path == "/api/update_stage":
            lead_id = payload.get("lead_id")
            new_stage = payload.get("stage")
            sheets.update_stage(lead_id, new_stage)
            self._send_json({"ok": True})

        elif self.path == "/api/regenerate_draft":
            lead_id = payload.get("lead_id")
            lead = sheets.get_lead_by_id(lead_id) or {}
            d = followup.draft_followup(lead, config.GEMINI_API_KEY)
            full_msg = f"Subject: {d['subject']}\n\n{d['message']}" if d.get("subject") else d.get("message", "")
            sheets.save_draft(lead_id, full_msg)
            self._send_json({"draft_text": full_msg})

        else:
            self.send_error(404)


if __name__ == "__main__":
    logo_found = _find_logo_file()
    print(f"\nLogo detected: {logo_found if logo_found else 'None (using AB badge fallback)'}")
    url = f"http://localhost:{PORT}"
    print(f"🚀 AlphaBuild Assistant running at: {url}\n")
    webbrowser.open(url)
    server = HTTPServer(("127.0.0.1", PORT), RequestHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")

