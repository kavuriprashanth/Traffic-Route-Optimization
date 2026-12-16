import React from 'react';
import { BookOpen, Atom, Zap, Cpu, Compass } from 'lucide-react';

export default function MathTheoryPage() {
  return (
    <div className="platform-page-scroll">
      <div style={{ maxWidth: '1080px', margin: '0 auto', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div style={{
            width: '38px',
            height: '38px',
            borderRadius: '10px',
            background: 'rgba(146, 112, 255, 0.14)',
            border: '1px solid rgba(146, 112, 255, 0.32)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: '#9270FF'
          }}>
            <BookOpen size={20} />
          </div>
          <div>
            <h1 style={{ fontSize: '1.3rem', fontWeight: 700, color: '#F1F5F9', margin: 0 }}>
              Mathematical &amp; Algorithmic Formulations
            </h1>
            <p style={{ fontSize: '0.82rem', color: '#94A3B8', margin: '0.15rem 0 0 0' }}>
              Theoretical foundations of Quantum-Inspired Intelligent Traffic Route Optimization
            </p>
          </div>
        </div>

        <section style={{
          background: '#0C1929',
          padding: '1.25rem',
          borderRadius: '12px',
          border: '1px solid rgba(148, 163, 184, 0.14)'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#00D9FF', fontWeight: 600, fontSize: '0.95rem', marginBottom: '0.6rem' }}>
            <Compass size={17} />
            <span>1. Bureau of Public Roads (BPR) Latency Formulation</span>
          </div>
          <p style={{ color: '#CBD5E1', fontSize: '0.84rem', lineHeight: 1.6, marginBottom: '0.75rem' }}>
            In transportation networks, as traffic volume on a link approaches its physical capacity, speed drops non-linearly. We model this using the standard BPR cost function:
          </p>
          <div style={{
            background: '#07111F',
            padding: '0.85rem 1rem',
            borderRadius: '8px',
            border: '1px solid rgba(148, 163, 184, 0.12)',
            fontFamily: 'var(--font-mono)',
            fontSize: '0.88rem',
            color: '#00D9FF',
            textAlign: 'center'
          }}>
            t_e(V_e) = t_0(e) · [ 1 + α · ( V_e / C_e )^β ]
          </div>
          <p style={{ fontSize: '0.78rem', color: '#94A3B8', marginTop: '0.65rem', lineHeight: 1.5 }}>
            Where <strong>t_0(e)</strong> is free-flow travel time, <strong>V_e</strong> is flow volume, <strong>C_e</strong> is effective capacity, <strong>α = 0.15</strong>, and <strong>β = 4.0</strong>. When volume exceeds capacity (V/C &gt; 1), latency spikes non-linearly, causing gridlock.
          </p>
        </section>

        <section style={{
          background: '#0C1929',
          padding: '1.25rem',
          borderRadius: '12px',
          border: '1px solid rgba(148, 163, 184, 0.14)'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#00D9FF', fontWeight: 600, fontSize: '0.95rem', marginBottom: '0.6rem' }}>
            <Atom size={17} />
            <span>2. Quantum-Inspired Genetic Algorithm (QGA)</span>
          </div>
          <p style={{ color: '#CBD5E1', fontSize: '0.84rem', lineHeight: 1.6, marginBottom: '0.75rem' }}>
            Unlike classical binary chromosomes that represent a single fixed state, a <strong>Q-bit chromosome</strong> simultaneously represents a probabilistic superposition of candidate routes:
          </p>
          <div style={{
            background: '#07111F',
            padding: '0.85rem 1rem',
            borderRadius: '8px',
            border: '1px solid rgba(148, 163, 184, 0.12)',
            fontFamily: 'var(--font-mono)',
            fontSize: '0.88rem',
            color: '#00D9FF',
            textAlign: 'center'
          }}>
            |ψ_j⟩ = cos(θ_j)|0⟩ + sin(θ_j)|1⟩, &nbsp;&nbsp; with |α_j|² + |β_j|² = 1
          </div>
          <p style={{ color: '#CBD5E1', fontSize: '0.84rem', lineHeight: 1.6, marginTop: '0.75rem', marginBottom: '0.5rem' }}>
            <strong>Quantum Rotation Gate U(Δθ):</strong> Population diversity is preserved while rotating the phase angle θ toward the global best route configuration:
          </p>
          <div style={{
            background: '#07111F',
            padding: '0.85rem 1rem',
            borderRadius: '8px',
            border: '1px solid rgba(148, 163, 184, 0.12)',
            fontFamily: 'var(--font-mono)',
            fontSize: '0.84rem',
            color: '#9270FF',
            textAlign: 'center'
          }}>
            [ α'_j , β'_j ]^T = [ cos(Δθ_j) &nbsp; -sin(Δθ_j) ; &nbsp; sin(Δθ_j) &nbsp; cos(Δθ_j) ] · [ α_j , β_j ]^T
          </div>
        </section>

        <section style={{
          background: '#0C1929',
          padding: '1.25rem',
          borderRadius: '12px',
          border: '1px solid rgba(148, 163, 184, 0.14)'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#9270FF', fontWeight: 600, fontSize: '0.95rem', marginBottom: '0.6rem' }}>
            <Zap size={17} />
            <span>3. Simulated Quantum Annealing (QUBO &amp; Transverse Field)</span>
          </div>
          <p style={{ color: '#CBD5E1', fontSize: '0.84rem', lineHeight: 1.6, marginBottom: '0.75rem' }}>
            Multi-vehicle routing is mapped to a Quadratic Unconstrained Binary Optimization (QUBO) problem via a Transverse-Field Ising Hamiltonian:
          </p>
          <div style={{
            background: '#07111F',
            padding: '0.85rem 1rem',
            borderRadius: '8px',
            border: '1px solid rgba(148, 163, 184, 0.12)',
            fontFamily: 'var(--font-mono)',
            fontSize: '0.84rem',
            color: '#9270FF',
            textAlign: 'center'
          }}>
            H(t) = s(t) · [ Σ Cost(p_v) + λ Σ max(0, V_e - C_e)² ] - (1 - s(t)) · Γ_0 Σ σ_x
          </div>
          <p style={{ color: '#CBD5E1', fontSize: '0.84rem', lineHeight: 1.6, marginTop: '0.75rem' }}>
            The decaying transverse field factor <strong>Γ(t)</strong> in classical simulated annealing introduces barrier-escape acceptance probabilities across high-congestion local minima (classical Monte Carlo approximation; not physical quantum hardware execution).
          </p>
        </section>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1.25rem' }}>
          <section style={{
            background: '#0C1929',
            padding: '1.25rem',
            borderRadius: '12px',
            border: '1px solid rgba(148, 163, 184, 0.14)'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#FFB547', fontWeight: 600, fontSize: '0.95rem', marginBottom: '0.6rem' }}>
              <Cpu size={17} />
              <span>4. Benchmark Assignment &amp; Theoretical PoA Context</span>
            </div>
            <p style={{ color: '#CBD5E1', fontSize: '0.84rem', lineHeight: 1.6 }}>
              In routing theory, uncoordinated User Equilibrium (UE) and centralized System Optimum (SO) define the theoretical Price of Anarchy (<em>PoA = TSTT(UE) / TSTT(SO)</em>). Because this application evaluates single-pass greedy Dijkstra and finite-iteration heuristics rather than exact iterative Wardrop equilibrium, analytics display direct <strong>Total System Travel Time (TSTT) comparisons</strong> rather than formal PoA proofs.
            </p>
          </section>

          <section style={{
            background: '#0C1929',
            padding: '1.25rem',
            borderRadius: '12px',
            border: '1px solid rgba(148, 163, 184, 0.14)'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#18C98B', fontWeight: 600, fontSize: '0.95rem', marginBottom: '0.6rem' }}>
              <Compass size={17} />
              <span>5. Weighted Multi-Objective Scoring, Fuel &amp; Emissions</span>
            </div>
            <div style={{
              background: '#07111F',
              padding: '0.7rem 0.85rem',
              borderRadius: '8px',
              border: '1px solid rgba(148, 163, 184, 0.12)',
              fontFamily: 'var(--font-mono)',
              fontSize: '0.8rem',
              color: '#18C98B',
              textAlign: 'center',
              marginBottom: '0.65rem'
            }}>
              J(r) = w_t·T̃(r) + w_c·C̃(r) + w_d·D̃(r) + w_f·Ẽ_fuel(r) + w_e·Ẽ_co2(r) + P_incident
            </div>
            <div style={{ fontSize: '0.78rem', color: '#94A3B8', lineHeight: 1.55 }}>
              • <strong>Road Geometry:</strong> Stadia Maps Valhalla &amp; OpenStreetMap OSRM<br />
              • <strong>Traffic Model:</strong> Explicitly labeled simulated BPR latency + peak factors<br />
              • <strong>Fuel Model:</strong> Vehicle-specific L/100km baseline + idling delay penalty<br />
              • <strong>CO₂ Factor:</strong> 2.31 kg CO₂/L (petrol) / 2.68 kg CO₂/L (commercial diesel)
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
