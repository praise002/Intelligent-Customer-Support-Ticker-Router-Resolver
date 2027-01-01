def findNumber(arr, k):
    # arr, k(an integer I need to search for)
    # determine whether k exists
    # fn should return "YES" if the number exists
    # "NO" if the number doesn't exist
    if k in arr:
        return "YES"
    else:
        return "NO"

def findNumber2(arr, k):
    for num in arr:
        if num == k:
            return "YES"
        
    return "NO"

def oddNumbers(l, r):
    # l=lower limit, r-upper limit
    result = []
    for num in range(l, r + 1):  # python range excludes the ending number
        if num % 2 != 0:
            result.append(num)
            
    return result         

def oddNumbers2(l, r):
    return [num for num in range(l, r + 1) if num % 2 != 0]

# Dictionary FRequency counting
def count_ticket_statuses(tickets: list):
    counts = {}
    for ticket in tickets:
        status = ticket["status"]
        counts[status] = counts.get("status", 0) + 1
        
    return counts

# Finding duplicates in a list
def find_duplicates(ids):
    seen = set()
    duplicates = []
    
    for id in ids:
        if id in seen:
            if id in duplicates:
                pass
            duplicates.append(id)
        seen.add(id)
        
    return duplicates

# Two sum
def two_sum(nums, target):
    seen = {}
    for index, num in enumerate(nums):
        complement = target - num
        
        if complement in seen:
            return [seen[complement], index]
        
        seen[num] = index
        
    return []

if __name__ == '__main__':
    arr = [5, 8, 2, 10, 7]
    k = 10
    result = findNumber(arr, k)
    # print(result)
    # print(findNumber2(arr, k))
    # print(oddNumbers(4, 11))
    # print(oddNumbers2(4, 11))
    
    # tickets = [
    #     {"id": 1, "status": "open"},
    #     {"id": 2, "status": "closed"},
    #     {"id": 3, "status": "open"},
    #     {"id": 4, "status": "pending"},
    #     {"id": 5, "status": "closed"},
    #     {"id": 6, "status": "open"}
    # ]
    # print(count_ticket_statuses(tickets))
    
    # ids = [101, 102, 103, 101, 104, 102, 105]
    # print(find_duplicates(ids))
    
    nums = [2, 7, 11, 15]
    target = 9
    print(two_sum(nums, target))