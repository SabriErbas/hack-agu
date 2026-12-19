// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title Imece — teminatlı, dağıtık model eğitimi için zincir üstü hakem
/// @notice İş veren ödülü + kendi teminatını kilitler, worker'lar teminatla katılır.
///         Her turun başlangıç modeli, gönderilen güncellemeler (hash + loss) ve
///         kabul/ret kararları burada tutulur. Ağırlık dosyaları zincir dışındadır;
///         burada yalnızca sha256 hash'leri durur.
contract Imece {
    enum JobStatus { Open, Running, Finished, Abandoned }
    enum WorkerStatus { None, Active, Slashed }
    enum SubStatus { None, Submitted, Accepted, Rejected }

    struct Job {
        address requester;
        uint128 roundBudget;    // her tur kabul edilenlere bölünen ödül (wei)
        uint128 workerStake;    // worker teminatı (wei)
        uint128 requesterBond;  // iş veren teminatı (wei)
        uint32 numRounds;
        uint32 currentRound;    // 0 = başlamadı
        uint32 roundDuration;   // saniye
        uint64 roundDeadline;   // unix zamanı
        JobStatus status;
        bytes32 datasetHash;    // eğitim verisinin sha256'sı
        bytes32 valSetCommit;   // keccak256(abi.encodePacked(valSetHash, salt))
        bytes32 finalModelHash; // son turun sonunda oluşan modelin hash'i
        string name;
    }

    struct Worker {
        WorkerStatus status;
        uint32 accepted;
        uint32 rejected;
        uint128 earned;
        uint32 lastStep;        // reportProgress ile gelen son adım
        uint32 lastLoss;        // reportProgress ile gelen son loss × 1000
    }

    struct Submission {
        bytes32 updateHash;     // sha256(güncelleme.safetensors)
        uint32 trainLoss;       // loss × 1000
        SubStatus status;
    }

    struct Round {
        bytes32 globalHash;     // turun başlangıç modeli
        uint32 valLoss;         // tur sonu doğrulama loss'u × 1000
        bool finalized;
        string sample;          // modelin ürettiği örnek metin
    }

    uint256 public constant MAX_WORKERS = 16;
    uint256 public constant TIMEOUT_GRACE = 60;      // saniye
    uint256 public constant MAX_SAMPLE_BYTES = 160;

    uint256 public jobCount;
    uint256 public totalBurned;                      // yakılan = kontratta sonsuza dek kilitli
    mapping(address => uint256) public balances;     // çekilebilir bakiye (pull-payment)
    mapping(uint256 => bytes32) public revealedValSet;

    mapping(uint256 => Job) internal _jobs;
    mapping(uint256 => address[]) internal _workerList;
    mapping(uint256 => mapping(address => Worker)) internal _workers;
    mapping(uint256 => Round[]) internal _rounds;
    mapping(uint256 => mapping(uint32 => mapping(address => Submission))) internal _subs;
    mapping(uint256 => mapping(uint32 => mapping(bytes32 => bool))) internal _usedHash;

    event JobCreated(uint256 indexed jobId, address indexed requester, uint256 escrow);
    event WorkerJoined(uint256 indexed jobId, address indexed worker);
    event RoundStarted(uint256 indexed jobId, uint32 round, bytes32 globalHash, uint64 deadline);
    event UpdateSubmitted(
        uint256 indexed jobId, uint32 round, address indexed worker, bytes32 updateHash, uint32 trainLoss
    );
    event Progress(uint256 indexed jobId, address indexed worker, uint32 step, uint32 loss);
    event RoundFinalized(uint256 indexed jobId, uint32 round, uint32 valLoss, uint256 accepted, uint256 rejected);
    event Slashed(uint256 indexed jobId, address indexed worker, uint256 amount);
    event JobClosed(uint256 indexed jobId, JobStatus status);
    event ValSetRevealed(uint256 indexed jobId, bytes32 valSetHash);
    event Withdrawn(address indexed account, uint256 amount);

    // ------------------------------------------------------------------ iş yaşam döngüsü

    /// @notice msg.value == roundBudget * numRounds + requesterBond olmalı.
    function createJob(
        string calldata name,
        bytes32 datasetHash,
        bytes32 valSetCommit,
        uint32 numRounds,
        uint32 roundDuration,
        uint128 roundBudget,
        uint128 workerStake,
        uint128 requesterBond
    ) external payable returns (uint256 jobId) {
        require(numRounds > 0 && numRounds <= 100, "bad rounds");
        require(roundDuration >= 10 && roundDuration <= 1 days, "bad duration");
        require(bytes(name).length <= 64, "name too long");
        uint256 escrow = uint256(roundBudget) * numRounds + requesterBond;
        require(msg.value == escrow, "wrong value");

        jobId = ++jobCount;
        Job storage j = _jobs[jobId];
        j.requester = msg.sender;
        j.roundBudget = roundBudget;
        j.workerStake = workerStake;
        j.requesterBond = requesterBond;
        j.numRounds = numRounds;
        j.roundDuration = roundDuration;
        j.datasetHash = datasetHash;
        j.valSetCommit = valSetCommit;
        j.name = name;
        emit JobCreated(jobId, msg.sender, escrow);
    }

    /// @notice msg.value == workerStake olmalı. İş başlamadan katılınır.
    function joinJob(uint256 jobId) external payable {
        Job storage j = _job(jobId);
        require(j.status == JobStatus.Open, "not open");
        require(msg.sender != j.requester, "requester cannot work");
        require(msg.value == j.workerStake, "wrong value");
        Worker storage w = _workers[jobId][msg.sender];
        require(w.status == WorkerStatus.None, "already joined");
        require(_workerList[jobId].length < MAX_WORKERS, "job full");
        w.status = WorkerStatus.Active;
        _workerList[jobId].push(msg.sender);
        emit WorkerJoined(jobId, msg.sender);
    }

    function startJob(uint256 jobId, bytes32 initialGlobalHash) external {
        Job storage j = _job(jobId);
        require(msg.sender == j.requester, "only requester");
        require(j.status == JobStatus.Open, "not open");
        require(_workerList[jobId].length > 0, "no workers");
        require(initialGlobalHash != bytes32(0), "zero hash");
        j.status = JobStatus.Running;
        _openRound(jobId, j, initialGlobalHash);
    }

    // ------------------------------------------------------------------ worker tarafı

    function submitUpdate(uint256 jobId, uint32 round, bytes32 updateHash, uint32 trainLoss) external {
        Job storage j = _job(jobId);
        require(j.status == JobStatus.Running, "not running");
        require(round == j.currentRound, "wrong round");
        require(block.timestamp <= j.roundDeadline, "round closed");
        require(_workers[jobId][msg.sender].status == WorkerStatus.Active, "not active worker");
        Submission storage s = _subs[jobId][round][msg.sender];
        require(s.status == SubStatus.None, "already submitted");
        require(updateHash != bytes32(0) && updateHash != _rounds[jobId][round - 1].globalHash, "lazy update");
        require(!_usedHash[jobId][round][updateHash], "duplicate update");

        _usedHash[jobId][round][updateHash] = true;
        s.updateHash = updateHash;
        s.trainLoss = trainLoss;
        s.status = SubStatus.Submitted;
        emit UpdateSubmitted(jobId, round, msg.sender, updateHash, trainLoss);
    }

    /// @notice Eğitim sırasında canlı ilerleme (isteğe bağlı). Her worker yalnızca kendi slotuna yazar.
    function reportProgress(uint256 jobId, uint32 step, uint32 loss) external {
        Job storage j = _job(jobId);
        require(j.status == JobStatus.Running, "not running");
        Worker storage w = _workers[jobId][msg.sender];
        require(w.status == WorkerStatus.Active, "not active worker");
        w.lastStep = step;
        w.lastLoss = loss;
        emit Progress(jobId, msg.sender, step, loss);
    }

    // ------------------------------------------------------------------ doğrulayıcı (iş veren) tarafı

    /// @notice Turu kapatır: kabul edilenlere tur bütçesi bölünür, reddedilenlerin teminatı yakılır.
    ///         Kimse kabul edilmezse bütçe yakılır; böylece iş verenin dürüst güncellemeyi
    ///         reddederek para kazanma yolu yoktur. Son turda nextGlobalHash = final model.
    function finalizeRound(
        uint256 jobId,
        uint32 round,
        address[] calldata accepted,
        address[] calldata rejected,
        bytes32 nextGlobalHash,
        uint32 valLoss,
        string calldata sample
    ) external {
        Job storage j = _job(jobId);
        require(msg.sender == j.requester, "only requester");
        require(j.status == JobStatus.Running, "not running");
        require(round == j.currentRound, "wrong round");
        require(nextGlobalHash != bytes32(0), "zero hash");
        require(bytes(sample).length <= MAX_SAMPLE_BYTES, "sample too long");

        _slash(jobId, round, rejected, j.workerStake);
        _reward(jobId, round, accepted, j.roundBudget);
        _recordRound(jobId, round, valLoss, sample);
        emit RoundFinalized(jobId, round, valLoss, accepted.length, rejected.length);

        if (round == j.numRounds) {
            j.finalModelHash = nextGlobalHash;
            _finish(jobId, j);
        } else {
            _openRound(jobId, j, nextGlobalHash);
        }
    }

    /// @notice Doğrulama setinin hash'ini açıklar; herkes kabul/ret kararlarını yeniden üretebilir.
    function revealValSet(uint256 jobId, bytes32 valSetHash, bytes32 salt) external {
        Job storage j = _job(jobId);
        require(msg.sender == j.requester, "only requester");
        require(keccak256(abi.encodePacked(valSetHash, salt)) == j.valSetCommit, "commit mismatch");
        revealedValSet[jobId] = valSetHash;
        emit ValSetRevealed(jobId, valSetHash);
    }

    // ------------------------------------------------------------------ güvenlik ağları

    /// @notice İş veren turu zamanında kapatmazsa herkes çağırabilir: kalan ödül ve iş veren
    ///         teminatı aktif worker'lara eşit bölünür, teminatları iade edilir.
    function claimTimeout(uint256 jobId) external {
        Job storage j = _job(jobId);
        require(j.status == JobStatus.Running, "not running");
        require(block.timestamp > uint256(j.roundDeadline) + TIMEOUT_GRACE, "too early");

        uint256 remaining = uint256(j.roundBudget) * (j.numRounds - j.currentRound + 1) + j.requesterBond;
        address[] storage list = _workerList[jobId];
        uint256 active;
        for (uint256 i; i < list.length; ++i) {
            if (_workers[jobId][list[i]].status == WorkerStatus.Active) ++active;
        }

        j.status = JobStatus.Abandoned;
        if (active == 0) {
            balances[j.requester] += remaining;
        } else {
            uint256 share = remaining / active;
            uint256 stake = j.workerStake;
            for (uint256 i; i < list.length; ++i) {
                Worker storage w = _workers[jobId][list[i]];
                if (w.status != WorkerStatus.Active) continue;
                w.earned += uint128(share);
                balances[list[i]] += share + stake;
            }
            totalBurned += remaining - share * active;
        }
        emit JobClosed(jobId, JobStatus.Abandoned);
    }

    function withdraw() external {
        uint256 amount = balances[msg.sender];
        require(amount > 0, "nothing to withdraw");
        balances[msg.sender] = 0;
        // transfer()/send() değil: Monad'da 2300 gas soğuk SLOAD'a yetmez
        (bool ok,) = payable(msg.sender).call{value: amount}("");
        require(ok, "transfer failed");
        emit Withdrawn(msg.sender, amount);
    }

    // ------------------------------------------------------------------ okuma (dashboard bunları kullanır)

    function getJob(uint256 jobId) external view returns (Job memory) {
        return _job(jobId);
    }

    function getWorkers(uint256 jobId) external view returns (address[] memory addrs, Worker[] memory infos) {
        addrs = _workerList[jobId];
        infos = new Worker[](addrs.length);
        for (uint256 i; i < addrs.length; ++i) {
            infos[i] = _workers[jobId][addrs[i]];
        }
    }

    /// @dev [0] = tur 1
    function getRounds(uint256 jobId) external view returns (Round[] memory) {
        return _rounds[jobId];
    }

    function getSubmissions(uint256 jobId, uint32 round)
        external
        view
        returns (address[] memory addrs, Submission[] memory subs)
    {
        addrs = _workerList[jobId];
        subs = new Submission[](addrs.length);
        for (uint256 i; i < addrs.length; ++i) {
            subs[i] = _subs[jobId][round][addrs[i]];
        }
    }

    // ------------------------------------------------------------------ iç yardımcılar

    function _job(uint256 jobId) internal view returns (Job storage j) {
        j = _jobs[jobId];
        require(j.requester != address(0), "no such job");
    }

    function _openRound(uint256 jobId, Job storage j, bytes32 globalHash) internal {
        j.currentRound += 1;
        uint64 deadline = uint64(block.timestamp) + j.roundDuration;
        j.roundDeadline = deadline;
        _rounds[jobId].push(Round({globalHash: globalHash, valLoss: 0, finalized: false, sample: ""}));
        emit RoundStarted(jobId, j.currentRound, globalHash, deadline);
    }

    function _slash(uint256 jobId, uint32 round, address[] calldata list, uint256 stake) internal {
        for (uint256 i; i < list.length; ++i) {
            address a = list[i];
            Submission storage s = _subs[jobId][round][a];
            require(s.status == SubStatus.Submitted, "not submitted");
            s.status = SubStatus.Rejected;
            Worker storage w = _workers[jobId][a];
            w.status = WorkerStatus.Slashed;
            w.rejected += 1;
            totalBurned += stake;
            emit Slashed(jobId, a, stake);
        }
    }

    function _reward(uint256 jobId, uint32 round, address[] calldata list, uint256 budget) internal {
        uint256 n = list.length;
        uint256 share = n == 0 ? 0 : budget / n;
        for (uint256 i; i < n; ++i) {
            address a = list[i];
            Submission storage s = _subs[jobId][round][a];
            require(s.status == SubStatus.Submitted, "not submitted");
            s.status = SubStatus.Accepted;
            Worker storage w = _workers[jobId][a];
            w.accepted += 1;
            w.earned += uint128(share);
            balances[a] += share;
        }
        totalBurned += budget - share * n; // kabul yoksa tamamı, varsa küsurat
    }

    function _recordRound(uint256 jobId, uint32 round, uint32 valLoss, string calldata sample) internal {
        Round storage r = _rounds[jobId][round - 1];
        r.valLoss = valLoss;
        r.finalized = true;
        r.sample = sample;
    }

    function _finish(uint256 jobId, Job storage j) internal {
        j.status = JobStatus.Finished;
        address[] storage list = _workerList[jobId];
        uint256 stake = j.workerStake;
        for (uint256 i; i < list.length; ++i) {
            if (_workers[jobId][list[i]].status == WorkerStatus.Active) balances[list[i]] += stake;
        }
        balances[j.requester] += j.requesterBond;
        emit JobClosed(jobId, JobStatus.Finished);
    }
}
