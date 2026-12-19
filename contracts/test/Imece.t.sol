// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Test} from "forge-std/Test.sol";
import {Imece} from "../src/Imece.sol";

contract ImeceTest is Test {
    Imece internal im;
    address internal req = makeAddr("requester");
    address internal w1 = makeAddr("w1");
    address internal w2 = makeAddr("w2");
    address internal cheat = makeAddr("cheater");

    uint128 internal constant BUDGET = 0.05 ether;
    uint128 internal constant STAKE = 0.1 ether;
    uint128 internal constant BOND = 0.2 ether;
    uint32 internal constant ROUNDS = 2;
    uint32 internal constant DURATION = 60;

    function setUp() public {
        im = new Imece();
        vm.deal(req, 10 ether);
        vm.deal(w1, 1 ether);
        vm.deal(w2, 1 ether);
        vm.deal(cheat, 1 ether);
    }

    function _startedJob() internal returns (uint256 id) {
        vm.prank(req);
        id = im.createJob{value: uint256(BUDGET) * ROUNDS + BOND}(
            "test",
            keccak256("data"),
            keccak256(abi.encodePacked(bytes32("val"), bytes32("salt"))),
            ROUNDS,
            DURATION,
            BUDGET,
            STAKE,
            BOND
        );
        vm.prank(w1);
        im.joinJob{value: STAKE}(id);
        vm.prank(w2);
        im.joinJob{value: STAKE}(id);
        vm.prank(cheat);
        im.joinJob{value: STAKE}(id);
        vm.prank(req);
        im.startJob(id, keccak256("g0"));
    }

    function _submit(uint256 id, uint32 r, address w, bytes32 h) internal {
        vm.prank(w);
        im.submitUpdate(id, r, h, 2345);
    }

    function _pair(address a, address b) internal pure returns (address[] memory l) {
        l = new address[](2);
        l[0] = a;
        l[1] = b;
    }

    function _one(address a) internal pure returns (address[] memory l) {
        l = new address[](1);
        l[0] = a;
    }

    function test_FullJobWithSlash() public {
        uint256 id = _startedJob();
        _submit(id, 1, w1, keccak256("u1"));
        _submit(id, 1, w2, keccak256("u2"));
        _submit(id, 1, cheat, keccak256("noise"));

        vm.prank(req);
        im.finalizeRound(id, 1, _pair(w1, w2), _one(cheat), keccak256("g1"), 2100, "merhaba");
        assertEq(im.balances(w1), BUDGET / 2);
        assertEq(im.totalBurned(), STAKE);

        vm.expectRevert(bytes("not active worker"));
        vm.prank(cheat);
        im.submitUpdate(id, 2, keccak256("x"), 1);

        _submit(id, 2, w1, keccak256("u3"));
        _submit(id, 2, w2, keccak256("u4"));
        vm.prank(req);
        im.finalizeRound(id, 2, _pair(w1, w2), new address[](0), keccak256("final"), 1900, "son");

        Imece.Job memory j = im.getJob(id);
        assertEq(uint8(j.status), uint8(Imece.JobStatus.Finished));
        assertEq(j.finalModelHash, keccak256("final"));
        assertEq(im.balances(w1), BUDGET + STAKE);
        assertEq(im.balances(req), BOND);
        assertEq(im.balances(cheat), 0);

        Imece.Round[] memory rounds = im.getRounds(id);
        assertEq(rounds.length, 2);
        assertEq(rounds[1].globalHash, keccak256("g1"));
        assertEq(rounds[0].sample, "merhaba");

        uint256 before = w1.balance;
        vm.prank(w1);
        im.withdraw();
        assertEq(w1.balance, before + BUDGET + STAKE);
        // kontrattaki para = çekilmemiş bakiyeler + yakılan
        assertEq(address(im).balance, im.balances(w2) + im.balances(req) + im.totalBurned());
    }

    function test_RejectsLazyDuplicateAndRepeat() public {
        uint256 id = _startedJob();
        vm.expectRevert(bytes("lazy update"));
        vm.prank(w1);
        im.submitUpdate(id, 1, keccak256("g0"), 1);

        _submit(id, 1, w1, keccak256("u1"));
        vm.expectRevert(bytes("duplicate update"));
        vm.prank(w2);
        im.submitUpdate(id, 1, keccak256("u1"), 1);

        vm.expectRevert(bytes("already submitted"));
        vm.prank(w1);
        im.submitUpdate(id, 1, keccak256("u9"), 1);
    }

    function test_LateSubmissionReverts() public {
        uint256 id = _startedJob();
        vm.warp(block.timestamp + DURATION + 1);
        vm.expectRevert(bytes("round closed"));
        vm.prank(w1);
        im.submitUpdate(id, 1, keccak256("u1"), 1);
    }

    function test_OnlyRequesterFinalizes() public {
        uint256 id = _startedJob();
        _submit(id, 1, w1, keccak256("u1"));
        vm.expectRevert(bytes("only requester"));
        vm.prank(w1);
        im.finalizeRound(id, 1, _one(w1), new address[](0), keccak256("g1"), 1, "");
    }

    function test_NoAcceptedBurnsBudget() public {
        uint256 id = _startedJob();
        _submit(id, 1, cheat, keccak256("noise"));
        vm.prank(req);
        im.finalizeRound(id, 1, new address[](0), _one(cheat), keccak256("g0b"), 4000, "");
        assertEq(im.totalBurned(), STAKE + BUDGET);
    }

    function test_TimeoutPaysActiveWorkers() public {
        uint256 id = _startedJob();
        uint256 deadline = im.getJob(id).roundDeadline;
        vm.warp(deadline + im.TIMEOUT_GRACE());
        vm.expectRevert(bytes("too early"));
        im.claimTimeout(id);

        vm.warp(deadline + im.TIMEOUT_GRACE() + 1);
        im.claimTimeout(id);
        uint256 share = (uint256(BUDGET) * ROUNDS + BOND) / 3;
        assertEq(im.balances(w1), share + STAKE);
        assertEq(uint8(im.getJob(id).status), uint8(Imece.JobStatus.Abandoned));
        assertEq(address(im).balance, 3 * (share + STAKE) + im.totalBurned());
    }

    function test_JoinRules() public {
        vm.prank(req);
        uint256 id = im.createJob{value: uint256(BUDGET) * ROUNDS + BOND}(
            "t", bytes32(0), bytes32(0), ROUNDS, DURATION, BUDGET, STAKE, BOND
        );
        vm.expectRevert(bytes("wrong value"));
        vm.prank(w1);
        im.joinJob{value: STAKE - 1}(id);

        vm.expectRevert(bytes("requester cannot work"));
        vm.prank(req);
        im.joinJob{value: STAKE}(id);

        vm.prank(w1);
        im.joinJob{value: STAKE}(id);
        vm.expectRevert(bytes("already joined"));
        vm.prank(w1);
        im.joinJob{value: STAKE}(id);
    }

    function test_ProgressAndValSetReveal() public {
        uint256 id = _startedJob();
        vm.prank(w1);
        im.reportProgress(id, 50, 2500);
        (, Imece.Worker[] memory infos) = im.getWorkers(id);
        assertEq(infos[0].lastStep, 50);
        assertEq(infos[0].lastLoss, 2500);

        vm.expectRevert(bytes("commit mismatch"));
        vm.prank(req);
        im.revealValSet(id, bytes32("val"), bytes32("wrong"));

        vm.prank(req);
        im.revealValSet(id, bytes32("val"), bytes32("salt"));
        assertEq(im.revealedValSet(id), bytes32("val"));
    }
}
