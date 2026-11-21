// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract SupplyChain {
    address public owner;

    struct Medicine {
        string code;
        string name;
        string description;
        address manufacturer;
        uint256 registeredAt;
        bool exists;
    }

    struct Batch {
        string id;
        string batchNumber;
        string medicineCode;
        uint256 quantity;
        string qrCodeValue;
        address currentOwner;
        string ipfsHash;
        bool isVerified;
        bool exists;
        uint256 createdAt;
    }

    struct TransactionHistoryRecord {
        address from;
        address to;
        uint256 timestamp;
        uint256 blockNumber;
        string action;
    }

    // Mappings
    mapping(string => Medicine) private medicines;
    mapping(string => Batch) private batches;
    mapping(string => TransactionHistoryRecord[]) private batchHistory;
    mapping(address => bool) public approvedManufacturers;

    // Events
    event MedicineRegistered(string indexed code, string name, address indexed manufacturer);
    event BatchRegistered(string indexed id, string batchNumber, string medicineCode, address indexed manufacturer);
    event OwnershipTransferred(string indexed batchId, address indexed previousOwner, address indexed newOwner, uint256 timestamp);
    event ManufacturerApproved(address indexed manufacturer);
    event ManufacturerRevoked(address indexed manufacturer);

    modifier onlyOwner() {
        require(msg.sender == owner, "Only the contract owner can perform this action");
        _;
    }

    modifier onlyApprovedManufacturer() {
        require(approvedManufacturers[msg.sender], "Only approved manufacturers can perform this action");
        _;
    }

    modifier batchExists(string memory batchId) {
        require(batches[batchId].exists, "Batch does not exist");
        _;
    }

    constructor() {
        owner = msg.sender;
    }

    /**
     * @dev Approve a manufacturer address to register medicines and store batches.
     * Only callable by the contract owner.
     */
    function approveManufacturer(address _manufacturer) public onlyOwner {
        require(_manufacturer != address(0), "Cannot approve the zero address");
        require(!approvedManufacturers[_manufacturer], "Manufacturer is already approved");
        approvedManufacturers[_manufacturer] = true;
        emit ManufacturerApproved(_manufacturer);
    }

    /**
     * @dev Revoke a manufacturer's approval to register medicines and store batches.
     * Only callable by the contract owner.
     */
    function revokeManufacturer(address _manufacturer) public onlyOwner {
        require(approvedManufacturers[_manufacturer], "Manufacturer is not approved");
        approvedManufacturers[_manufacturer] = false;
        emit ManufacturerRevoked(_manufacturer);
    }

    /**
     * @dev Register a new medicine in the system.
     */
    function registerMedicine(
        string memory _code,
        string memory _name,
        string memory _description
    ) public onlyApprovedManufacturer {
        require(!medicines[_code].exists, "Medicine with this code already registered");
        require(bytes(_code).length > 0, "Medicine code cannot be empty");

        medicines[_code] = Medicine({
            code: _code,
            name: _name,
            description: _description,
            manufacturer: msg.sender,
            registeredAt: block.timestamp,
            exists: true
        });

        emit MedicineRegistered(_code, _name, msg.sender);
    }

    /**
     * @dev Register a new batch of medicine.
     */
    function storeBatch(
        string memory _id,
        string memory _batchNumber,
        string memory _medicineCode,
        uint256 _quantity,
        string memory _qrCodeValue,
        string memory _ipfsHash
    ) public onlyApprovedManufacturer {
        require(!batches[_id].exists, "Batch with this ID already registered");
        require(bytes(_id).length > 0, "Batch ID cannot be empty");
        
        batches[_id] = Batch({
            id: _id,
            batchNumber: _batchNumber,
            medicineCode: _medicineCode,
            quantity: _quantity,
            qrCodeValue: _qrCodeValue,
            currentOwner: msg.sender,
            ipfsHash: _ipfsHash,
            isVerified: true,
            exists: true,
            createdAt: block.timestamp
        });

        // Add to history
        batchHistory[_id].push(TransactionHistoryRecord({
            from: address(0),
            to: msg.sender,
            timestamp: block.timestamp,
            blockNumber: block.number,
            action: "Creation"
        }));

        emit BatchRegistered(_id, _batchNumber, _medicineCode, msg.sender);
    }

    /**
     * @dev Transfer ownership of a batch to a new participant.
     */
    function transferOwnership(
        string memory _batchId,
        address _newOwner
    ) public batchExists(_batchId) {
        Batch storage batch = batches[_batchId];
        require(batch.currentOwner == msg.sender, "Only current owner can transfer batch");
        require(_newOwner != address(0), "Cannot transfer to the zero address");
        require(_newOwner != msg.sender, "Cannot transfer ownership to yourself");

        address previousOwner = batch.currentOwner;
        batch.currentOwner = _newOwner;

        // Add transfer to transaction history
        batchHistory[_batchId].push(TransactionHistoryRecord({
            from: previousOwner,
            to: _newOwner,
            timestamp: block.timestamp,
            blockNumber: block.number,
            action: "Transfer"
        }));

        emit OwnershipTransferred(_batchId, previousOwner, _newOwner, block.timestamp);
    }

    /**
     * @dev Verify if a batch is valid and return verification status.
     */
    function verifyBatch(string memory _batchId) public view returns (bool) {
        if (!batches[_batchId].exists) {
            return false;
        }
        return batches[_batchId].isVerified;
    }

    /**
     * @dev Retrieve full batch details.
     */
    function getBatch(string memory _batchId)
        public
        view
        batchExists(_batchId)
        returns (
            string memory id,
            string memory batchNumber,
            string memory medicineCode,
            uint256 quantity,
            string memory qrCodeValue,
            address currentOwner,
            string memory ipfsHash,
            bool isVerified
        )
    {
        Batch memory batch = batches[_batchId];
        return (
            batch.id,
            batch.batchNumber,
            batch.medicineCode,
            batch.quantity,
            batch.qrCodeValue,
            batch.currentOwner,
            batch.ipfsHash,
            batch.isVerified
        );
    }

    /**
     * @dev Retrieve registration details of a medicine.
     */
    function getMedicine(string memory _code)
        public
        view
        returns (
            string memory code,
            string memory name,
            string memory description,
            address manufacturer,
            uint256 registeredAt,
            bool exists
        )
    {
        require(medicines[_code].exists, "Medicine not registered");
        Medicine memory med = medicines[_code];
        return (
            med.code,
            med.name,
            med.description,
            med.manufacturer,
            med.registeredAt,
            med.exists
        );
    }

    /**
     * @dev Retrieve the complete tracking/transaction history of a batch.
     */
    function getBatchHistory(string memory _batchId)
        public
        view
        batchExists(_batchId)
        returns (TransactionHistoryRecord[] memory)
    {
        return batchHistory[_batchId];
    }
}
