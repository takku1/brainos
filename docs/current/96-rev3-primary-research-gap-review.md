# Rev3 primary-source gap review

2026-12-01. Targeted primary-source pass, not an exhaustive systematic review
or a novelty assessment. Claims below distinguish source results from our
inferences for BrainOS. Full text was accessed for Herlihy/Wing, Birrell/Nelson
and Leijen; CQS, PCGrad and the learning papers were checked through their
primary abstracts/records. No cited implementation was reproduced here.

## Execution and consolidation

| Source and verified scope | BrainOS implication (our inference) | Current disposition |
| --- | --- | --- |
| [Herlihy & Wing 1990: Linearizability](https://www.cs.columbia.edu/~wing/publications/HerlihyWing90.pdf): operations have atomic points consistent with real-time ordering | Declare the commit point for competence, binding state, job receipt and resource charge; testing one object alone does not prove all lifecycle transactions correct | New staged jobs commit those Store records in one transaction. No formal proof for the complete ecology is claimed |
| [Leijen 2017: Structured Asynchrony with Algebraic Effects](https://www.microsoft.com/en-us/research/wp-content/uploads/2017/05/asynceffects-msr-tr-2017-21.pdf): scoped interleaving, cancellation, timeouts and strand-local state | Activity ownership, dependency invalidation and binding-local state need explicit contracts, rather than another permanent cell per activity | Phase 0 has explicit ownership and bounded-step suspend/resume. Arbitrary asynchronous cancellation and cleanup are not implemented |
| [Flatt & Findler 2004: Kill-Safe Synchronization Abstractions](https://users.cs.utah.edu/plt/kill-safe/): terminating one task must not incapacitate shared abstractions | Do not kill a computation in the middle of state promotion; failed/cancelled participants must not leave dependent work permanently live | Cancellation is refused while its staged callback is running. Retirement invalidates bindings; interrupted admission/promotion has fault tests. General kill-safety remains unproved |
| [Birrell & Nelson 1984: Implementing RPC](https://www.cs.cmu.edu/afs/cs/academic/class/15712-s19/www/papers/birrell84.pdf): failure semantics and duplicate-call handling are part of RPC design | Separate a terminal local receipt from knowledge that an external effect occurred; a retry key alone does not close the crash-after-effect gap | New interrupted jobs reconcile to unknown and conservatively charge the cap without blind replay. Legacy Runtime.recover remains at-least-once for idempotent effects |
| [Koval et al., CQS, PLDI 2023](https://arxiv.org/abs/2111.12682): fair abortable synchronization requires dedicated algorithms and proofs | Fair dispatch and cancellation are distinct obligations; bounded examples do not imply general starvation freedom | Least-recent activity dispatch is tested on a finite ready set. Unlimited arrivals, adversarial callbacks, multiworker abortability and formal liveness are open |
| [Blumofe & Leiserson 1999: work stealing](https://doi.org/10.1145/324133.324234): expected scheduling bound for fully strict computations | Do not transfer that bound to arbitrary shared cognitive dependency graphs or call one-worker interleaving parallel speedup | Phase 0 uses one existing Scheduler and worker. No work-stealing or latency theorem is claimed |

## Learning, research value and changing environments

| Source and verified scope | BrainOS implication (our inference) | Required experiment or contract |
| --- | --- | --- |
| [Yu et al. 2020: Gradient Surgery for Multi-Task Learning](https://arxiv.org/abs/2001.06782): projecting conflicting gradients improved results on tested multitask problems | A serialized version commit prevents stale overwrites but does not solve gradient interference or prove division necessary | Compare serialization, conditioning, shared heads, gradient projection and separation at matched resource caps; include optimizer/preprocessing state in competence artifacts before concurrent training |
| [Hay et al. 2012: Selecting Computations](https://arxiv.org/abs/1207.5879): metalevel computation selection differs from ordinary bandit reward collection | Source/action running means mix downstream competence and information value; they are engineering controls, not calibrated EVSI | Compare externally scored decisions with/without a query using a fixed continuation policy and declared horizon; charge evaluation and query costs |
| [Dudík et al. 2011: Doubly Robust Policy Evaluation and Learning](https://arxiv.org/abs/1103.4601): historical action allocation biases policy evaluation; reward/past-policy models trade bias and variance | Logs from adaptive policies cannot by themselves identify the benefit of skipped alternatives | Use matched randomized controls first; log context, chosen action, behavior probability where known, policy/competence version and outcome horizon. Do not invent propensities for deterministic UCB decisions or claim unsupported counterfactual savings |
| [Garivier & Moulines: Non-Stationary Bandits](https://arxiv.org/abs/0805.3415): discounted and sliding-window UCB are analyzed for piecewise-changing rewards | Lifetime means can retain stale source preference; adding an epoch label alone does not establish change detection | Introduce one controlled source-quality change, compare stationary/discounted/windowed controls, calibrate detection separately and count false resets. The verified record is arXiv:0805.3415 |

## Prioritized unresolved contracts

1. One developmental proposal/trial owner across Forest and Organization,
   with a common held-out evaluation and rollback-cost contract. The new
   activity substrate does not accomplish this migration by itself.
2. Operator-declared operation prices, bounded callback execution and
   minimum-service admission across periodic ticks and ready jobs. Phase 0
   is trusted setup with explicit job costs, not an autonomous security sandbox.
3. Coalescing identity must include source, arguments, access scope, freshness
   and world version. The harness shares one explicit producer dependency;
   automatic equivalence detection, consumer reference counting and saved-cost
   attribution remain unimplemented. Cancelling a consumer must not cancel
   a producer still needed by another consumer.
4. Version the full learning artifact, not just parameter values. The first
   engineering learner is fixed; optimizer state, shared-training isolation,
   artifact retention and stale-checkpoint migration require additional gates.
5. Value retention from controlled reacquisition/avoidance measurements,
   separate native resource units and utility prices, and prevent double
   crediting. Memory bookkeeping corrections do not validate Memory-1.
6. General intent resolution, hierarchical scope joins, graceful cancellation
   of in-flight work, deadline service guarantees and multiworker histories
   remain beyond this cooperative one-worker slice.

The next integration step is a single trial-owner adapter against a copied
Forest fixture, gated on observer independence, retirement invalidation,
charging/rollback parity and restart continuity. Keep historical scientific
runners unchanged and use new manifests for new claims.
